// GTA streaming and window contracts. All handles are guest-only.
void CreateSemaphoreA(X86Context& c,std::uint8_t* b){
    const auto initial=static_cast<std::int32_t>(arg(c,b,1)),limit=static_cast<std::int32_t>(arg(c,b,2));
    std::string name;
    if(initial<0||limit<=0||initial>limit||!registry_string(b,arg(c,b,3),name))return file_fail(c,b,87,4);
    std::lock_guard lock(rt().sync_mutex);
    std::shared_ptr<Runtime::SyncObject> obj;
    if(!name.empty()){auto it=rt().sync_names.find(name);if(it!=rt().sync_names.end())obj=it->second.lock();}
    const bool existed=bool(obj);
    if(obj&&!obj->semaphore)return file_fail(c,b,6,4);
    if(!obj){obj=std::make_shared<Runtime::SyncObject>();obj->semaphore=true;
        obj->sem_count=static_cast<u32>(initial);obj->sem_limit=static_cast<u32>(limit);
        if(!name.empty())rt().sync_names[name]=obj;}
    const auto handle=rt().next_sync_handle++;rt().sync_handles.emplace(handle,obj);
    cars_store32(b,cars_fs_base(c)+0x34,existed?183:0);ret(c,b,handle,4);
}
void ReleaseSemaphore(X86Context& c,std::uint8_t* b){
    const auto count=static_cast<std::int32_t>(arg(c,b,1));const auto previous=arg(c,b,2);
    if(count<=0||(previous&&!valid_buffer(previous,4)))return file_fail(c,b,87,3);
    std::lock_guard lock(rt().sync_mutex);auto it=rt().sync_handles.find(arg(c,b,0));
    if(it==rt().sync_handles.end()||!it->second->semaphore)return file_fail(c,b,6,3);
    auto& o=*it->second;
    if(static_cast<u32>(count)>o.sem_limit-o.sem_count)return file_fail(c,b,298,3);
    if(previous)cars_store32(b,previous,o.sem_count);
    o.sem_count+=static_cast<u32>(count);rt().sync_cv.notify_all();ret(c,b,1,3);
}
void WaitForSingleObjectEx(X86Context& c,std::uint8_t* b){
    // The non-alertable path shares the scheduler and wait semantics.
    // Alertable APC waits are not implemented; report failure explicitly.
    if(arg(c,b,2))return file_fail(c,b,120,3,0xffffffffu);
    wait_objects(c,b,false,3);
}
void GetThreadPriority(X86Context& c,std::uint8_t* b){
    auto handle=arg(c,b,0);std::shared_ptr<Runtime::SyncObject> obj;
    if(handle==0xfffffffeu){auto it=rt().threads_by_tid.find(sync_tid(c,b));if(it!=rt().threads_by_tid.end())obj=it->second;
        if(!obj)return ret(c,b,0,1); // initial guest thread has normal priority
    }else obj=thread_handle(handle);
    if(!obj||obj->signaled)return file_fail(c,b,6,1,0x7fffffffu);
    ret(c,b,static_cast<u32>(obj->priority),1);
}
void GetLogicalDriveStringsA(X86Context& c,std::uint8_t* b){
    constexpr char drives[]={'C',':','\\','\0','\0'};
    const auto cap=arg(c,b,0),out=arg(c,b,1);
    if(cap<sizeof(drives))return ret(c,b,sizeof(drives),2);
    if(!valid_buffer(out,sizeof(drives)))return file_fail(c,b,87,2);
    std::memcpy(b+out,drives,sizeof(drives));ret(c,b,sizeof(drives)-1,2);
}
void GetWindowRect(X86Context& c,std::uint8_t* b){
    const auto it=rt().window_rects.find(arg(c,b,0));const auto out=arg(c,b,1);
    if(it==rt().window_rects.end())return file_fail(c,b,1400,2);
    if(!valid_buffer(out,16))return file_fail(c,b,87,2);
    const auto& r=it->second;
    cars_store32(b,out,r[0]);cars_store32(b,out+4,r[1]);
    cars_store32(b,out+8,r[0]+r[2]);cars_store32(b,out+12,r[1]+r[3]);ret(c,b,1,2);
}
void SetWindowTextA(X86Context& c,std::uint8_t* b){
    const auto hwnd=arg(c,b,0);std::string title;
    if(!rt().hwnds.contains(hwnd))return file_fail(c,b,1400,2);
    if(!registry_string(b,arg(c,b,1),title))return file_fail(c,b,87,2);
    rt().window_titles[hwnd]=std::move(title);ret(c,b,1,2);
}
void GetKeyState(X86Context& c,std::uint8_t* b){
    const auto key=arg(c,b,0);
    if(key>=256)return ret(c,b,0,1);
    if(rt().window)rt().window->read_keyboard(rt().directinput_keys,rt().keyboard_state);
    const auto value=rt().keyboard_state[key];
    ret(c,b,(value&0x80?0xff80u:0u)|(value&1u),1);
}
void RegisterClassA(X86Context& c,std::uint8_t* b){
    const auto p=arg(c,b,0);
    if(!valid_buffer(p,40))return file_fail(c,b,87,1);
    const auto proc=cars_load32(b,p+4),instance=cars_load32(b,p+16),name=cars_load32(b,p+36);
    std::string key;
    if(!proc||!valid_buffer(proc,1)||!name||!registry_string(b,name,key)||key.empty())return file_fail(c,b,87,1);
    key=lower(key);if(rt().window_classes.contains(key)||key=="static")return file_fail(c,b,1410,1);
    if(rt().next_class_atom>0xffff)return file_fail(c,b,8,1);
    const auto atom=rt().next_class_atom++;
    rt().window_classes.emplace(key,Runtime::WindowClass{atom,instance,proc,cars_load32(b,p),cars_load32(b,p+20)});
    ret(c,b,atom,1);
}
void SendMessageA(X86Context& c,std::uint8_t* b){
    const auto hwnd=arg(c,b,0),msg=arg(c,b,1);
    if(!rt().hwnds.contains(hwnd))return file_fail(c,b,1400,4);
    const auto proc=rt().window_procs[hwnd];
    if(!proc)return DefWindowProcA(c,b);
    if(!rt().guest_callback)throw std::runtime_error("SendMessageA: guest callback backend required");
    const std::array<u32,4> args{hwnd,msg,arg(c,b,2),arg(c,b,3)};
    const auto result=rt().guest_callback(c,proc,args);ret(c,b,result,4);
}
