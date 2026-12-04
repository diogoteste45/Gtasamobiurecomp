// GTA configuration, storage and multimedia timer contracts.
void LocalAlloc(X86Context& c,std::uint8_t* b){
    const auto flags=arg(c,b,0),size=arg(c,b,1);
    // LMEM_FIXED/LMEM_ZEROINIT only; movable handles require LocalLock.
    if(flags&~0x40u)return file_fail(c,b,120,2);
    const auto capacity=heap_capacity(size);
    const auto addr=heap_has_room(Runtime::process_heap,capacity)?find_heap_gap(capacity):0;
    if(!addr||!valid_buffer(addr,capacity))return file_fail(c,b,8,2);
    heap_insert_block(addr,Runtime::HeapBlock{Runtime::process_heap,capacity,size});
    rt().gta_local_blocks.insert(addr);
    if(flags&0x40u)std::memset(b+addr,0,size);
    ret(c,b,addr,2);
}
void LocalFree(X86Context& c,std::uint8_t* b){
    const auto addr=arg(c,b,0);
    if(!addr)return ret(c,b,0,1);
    auto block=rt().heap_blocks.find(addr);
    if(!rt().gta_local_blocks.contains(addr)||block==rt().heap_blocks.end()||
       block->second.owner!=Runtime::process_heap)return file_fail(c,b,6,1,addr);
    rt().gta_local_blocks.erase(addr);heap_erase_block(block);ret(c,b,0,1);
}
void GetDiskFreeSpaceA(X86Context& c,std::uint8_t* b){
    const auto input=arg(c,b,0);
    for(unsigned i=1;i<5;++i)if(!valid_buffer(arg(c,b,i),4))return file_fail(c,b,87,5);
    std::string path;
    if(!registry_string(b,input,path))return file_fail(c,b,87,5);
    const auto dir=resolve_guest_path(input?path:".");
    std::error_code ec;
    if(dir.empty()||!std::filesystem::is_directory(dir,ec))return file_fail(c,b,3,5);
    struct statvfs info{};
    if(statvfs(dir.c_str(),&info)!=0)return file_fail(c,b,file_error(errno),5);
    const std::uint64_t block=info.f_frsize?info.f_frsize:info.f_bsize;
    if(!block||block%512||block/512>0xffffffffu)return file_fail(c,b,120,5);
    // Scale cluster size as needed so the legacy DWORD cluster counts fit.
    std::uint64_t factor=1;
    while(std::uint64_t(info.f_blocks)/factor>0xffffffffu)factor*=2;
    if(block/512>0xffffffffu/factor)return file_fail(c,b,120,5);
    cars_store32(b,arg(c,b,1),static_cast<u32>(block/512*factor));
    cars_store32(b,arg(c,b,2),512);
    cars_store32(b,arg(c,b,3),static_cast<u32>(std::min<std::uint64_t>(info.f_bavail,info.f_blocks)/factor));
    cars_store32(b,arg(c,b,4),static_cast<u32>(std::uint64_t(info.f_blocks)/factor));ret(c,b,1,5);
}
void SetErrorMode(X86Context& c,std::uint8_t* b){
    const auto old=rt().gta_error_mode;
    // SEM_NOALIGNMENTFAULTEXCEPT is sticky after first set on Windows.
    rt().gta_error_mode=(arg(c,b,0)&0x8007u)|(old&4u);ret(c,b,old,1);
}
void RegCreateKeyExA(X86Context& c,std::uint8_t* b){
    const auto parent=arg(c,b,0),subp=arg(c,b,1),out=arg(c,b,7),disp=arg(c,b,8);
    auto path=registry_path(parent);std::string sub,cls;
    if(!path)return ret(c,b,6,9);
    if(!valid_buffer(out,4)||(disp&&!valid_buffer(disp,4))||arg(c,b,2)||
       !registry_string(b,subp,sub)||!registry_string(b,arg(c,b,3),cls))return ret(c,b,87,9);
    if(!cls.empty()||arg(c,b,4)||arg(c,b,6))return ret(c,b,120,9);
    if(!sub.empty())*path+="\\"+lower(sub);
    const bool existed=sub.empty()||rt().registry_keys.contains(*path);
    if(!existed){
        std::size_t pos=path->find('\\');
        while(pos!=std::string::npos){pos=path->find('\\',pos+1);rt().registry_keys.try_emplace(path->substr(0,pos));}
    }
    const auto handle=rt().next_registry_handle++;
    rt().registry_handles.emplace(handle,Runtime::RegistryHandle{*path,arg(c,b,5)});
    cars_store32(b,out,handle);if(disp)cars_store32(b,disp,existed?2u:1u);ret(c,b,0,9);
}
void AdjustWindowRect(X86Context& c,std::uint8_t* b){
    const auto rect=arg(c,b,0),style=arg(c,b,1),menu=arg(c,b,2);
    if(!valid_buffer(rect,16))return file_fail(c,b,87,3);
    // Same borderless virtual desktop restriction as AdjustWindowRectEx.
    if(menu||(style&0x00c40000u))return file_fail(c,b,120,3);
    ret(c,b,1,3);
}
void GetWindowLongA(X86Context& c,std::uint8_t* b){
    const auto hwnd=arg(c,b,0);
    auto it=rt().gta_window_info.find(hwnd);
    if(!rt().hwnds.contains(hwnd)||it==rt().gta_window_info.end())return file_fail(c,b,1400,2);
    const auto index=static_cast<std::int32_t>(arg(c,b,1));auto& w=it->second;
    switch(index){
        case -4:return ret(c,b,rt().window_procs[hwnd],2);
        case -6:return ret(c,b,w.instance,2);
        case -16:return ret(c,b,(w.style&~0x30000000u)|(rt().window_visible[hwnd]?0x10000000u:0u)|(rt().window_minimized[hwnd]?0x20000000u:0u),2);
        case -20:return ret(c,b,w.exstyle,2);
        case -21:return ret(c,b,w.userdata,2);
        default:return file_fail(c,b,1413,2);
    }
}
void SetWindowLongA(X86Context& c,std::uint8_t* b){
    const auto hwnd=arg(c,b,0),value=arg(c,b,2);
    auto it=rt().gta_window_info.find(hwnd);
    if(!rt().hwnds.contains(hwnd)||it==rt().gta_window_info.end())return file_fail(c,b,1400,3);
    const auto index=static_cast<std::int32_t>(arg(c,b,1));auto& w=it->second;u32 old=0;
    switch(index){
        case -4:
            if(!value||!valid_buffer(value,1))return file_fail(c,b,87,3);
            old=rt().window_procs[hwnd];rt().window_procs[hwnd]=value;break;
        case -6:old=w.instance;w.instance=value;break;
        case -16:
            old=(w.style&~0x30000000u)|(rt().window_visible[hwnd]?0x10000000u:0u)|(rt().window_minimized[hwnd]?0x20000000u:0u);
            if((old^value)&0x40000000u)return file_fail(c,b,120,3);
            w.style=value;rt().window_visible[hwnd]=(value&0x10000000u)!=0;
            rt().window_minimized[hwnd]=(value&0x20000000u)!=0;break;
        case -20:old=w.exstyle;w.exstyle=value;break;
        case -21:old=w.userdata;w.userdata=value;break;
        default:return file_fail(c,b,1413,3);
    }
    cars_store32(b,cars_fs_base(c)+0x34,0);ret(c,b,old,3);
}
void FindWindowA(X86Context& c,std::uint8_t* b){
    const auto cls=arg(c,b,0),title=arg(c,b,1);std::string key,name;
    if(cls&&cls<=0xffff){
        for(const auto& [n,w]:rt().window_classes)if(w.atom==cls){key=n;break;}
        if(key.empty())return ret(c,b,0,2);
    }else if(!registry_string(b,cls,key))return file_fail(c,b,87,2);
    if(!registry_string(b,title,name))return file_fail(c,b,87,2);
    key=lower(key);name=lower(name);u32 result=0;
    for(const auto& [hwnd,w]:rt().gta_window_info){
        if(!rt().hwnds.contains(hwnd)||(w.style&0x40000000u))continue;
        if(cls&&w.class_name!=key)continue;
        auto t=rt().window_titles.find(hwnd);
        if(title&&(t==rt().window_titles.end()||lower(t->second)!=name))continue;
        if(!result||hwnd<result)result=hwnd;
    }
    ret(c,b,result,2);
}
void timeGetDevCaps(X86Context& c,std::uint8_t* b){
    const auto p=arg(c,b,0);
    if(arg(c,b,1)<8||!valid_buffer(p,8))return ret(c,b,97,2);
    cars_store32(b,p,1);cars_store32(b,p+4,1000);ret(c,b,0,2);
}
void timeBeginPeriod(X86Context& c,std::uint8_t* b){
    const auto p=arg(c,b,0);
    if(!p||p>1000)return ret(c,b,97,1);
    // The monotonic guest clock already uses ms; do not change host policy.
    auto& refs=rt().gta_timer_periods[p];if(refs==0xffffffffu)return ret(c,b,97,1);
    ++refs;ret(c,b,0,1);
}
void timeEndPeriod(X86Context& c,std::uint8_t* b){
    const auto p=arg(c,b,0);auto it=rt().gta_timer_periods.find(p);
    if(it==rt().gta_timer_periods.end())return ret(c,b,97,1);
    if(!--it->second)rt().gta_timer_periods.erase(it);ret(c,b,0,1);
}
