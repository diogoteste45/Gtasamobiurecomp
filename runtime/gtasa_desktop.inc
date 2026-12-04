// Virtual guest desktop; no host cursor/window manipulation.
void lstrcmpiA(X86Context& c,std::uint8_t* b){
    std::string a,z;
    if(!arg(c,b,0)||!arg(c,b,1)||!registry_string(b,arg(c,b,0),a)||!registry_string(b,arg(c,b,1),z))
        return file_fail(c,b,87,2,0x7fffffffu);
    const auto loc=character_locale();
    auto fold=[&](unsigned char v){return towlower_l(ansi_to_utf16(v),loc);};
    auto less=[&](const std::string& x,const std::string& y){
        return std::lexicographical_compare(x.begin(),x.end(),y.begin(),y.end(),
            [&](unsigned char p,unsigned char q){return fold(p)<fold(q);});};
    ret(c,b,less(a,z)?0xffffffffu:less(z,a)?1u:0u,2);
}
void GetMenu(X86Context& c,std::uint8_t* b){
    const auto h=arg(c,b,0);auto it=rt().gta_window_info.find(h);
    if(!rt().hwnds.contains(h)||it==rt().gta_window_info.end()||(it->second.style&0x40000000u))
        return ret(c,b,0,1);
    const auto m=rt().gta_window_menus.find(h);ret(c,b,m==rt().gta_window_menus.end()?0:m->second,1);
}
void GetWindowPlacement(X86Context& c,std::uint8_t* b){
    const auto hwnd=arg(c,b,0),p=arg(c,b,1);auto it=rt().window_rects.find(hwnd);
    if(it==rt().window_rects.end())return file_fail(c,b,1400,2);
    if(!valid_buffer(p,44)||cars_load32(b,p)!=44)return file_fail(c,b,87,2);
    const auto& r=it->second;std::memset(b+p+4,0,40);
    const auto info=rt().gta_window_info.find(hwnd);
    const bool maximized=info!=rt().gta_window_info.end()&&(info->second.style&0x01000000u);
    cars_store32(b,p+8,!rt().window_visible[hwnd]?0u:rt().window_minimized[hwnd]?2u:maximized?3u:1u);
    for(unsigned i=0;i<4;++i)cars_store32(b,p+12+4*i,0xffffffffu);
    cars_store32(b,p+28,r[0]);cars_store32(b,p+32,r[1]);
    cars_store32(b,p+36,r[0]+r[2]);cars_store32(b,p+40,r[1]+r[3]);ret(c,b,1,2);
}
void ClipCursor(X86Context& c,std::uint8_t* b){
    const auto p=arg(c,b,0);const auto& d=rt().desktop;
    if(!p){rt().gta_clip.reset();return ret(c,b,1,1);}
    if(!valid_buffer(p,16))return file_fail(c,b,87,1);
    std::array<std::int32_t,4> r{};
    for(unsigned i=0;i<4;++i)r[i]=static_cast<std::int32_t>(cars_load32(b,p+4*i));
    r[0]=std::max(r[0],0);r[1]=std::max(r[1],0);
    r[2]=std::min(r[2],static_cast<std::int32_t>(d.width));r[3]=std::min(r[3],static_cast<std::int32_t>(d.height));
    if(r[2]<=r[0]||r[3]<=r[1])return file_fail(c,b,87,1);
    rt().gta_clip=r;
    rt().cursor_pos={static_cast<u32>(std::clamp(static_cast<std::int32_t>(rt().cursor_pos[0]),r[0],r[2]-1)),
        static_cast<u32>(std::clamp(static_cast<std::int32_t>(rt().cursor_pos[1]),r[1],r[3]-1))};
    ret(c,b,1,1);
}
void LoadCursorA(X86Context& c,std::uint8_t* b){
    const auto mod=arg(c,b,0),id=arg(c,b,1);
    switch(id){case 32512:case 32513:case 32514:case 32515:case 32516:
        case 32640:case 32641:case 32642:case 32643:case 32644:case 32645:
        case 32646:case 32648:case 32649:case 32650:case 32651:break;
        default:return file_fail(c,b,1814,2);}
    if(mod)return file_fail(c,b,120,2);
    const auto handle=0x73000000u+id*4u;rt().gta_cursors.insert(handle);ret(c,b,handle,2);
}
void SetCursor(X86Context& c,std::uint8_t* b){
    const auto h=arg(c,b,0);
    if(h&&!rt().gta_cursors.contains(h))return file_fail(c,b,6,1);
    const auto old=rt().gta_cursor;rt().gta_cursor=h;ret(c,b,old,1);
}
void GetKeyboardLayout(X86Context& c,std::uint8_t* b){
    const auto tid=arg(c,b,0);
    if(tid&&tid!=sync_tid(c,b)&&!rt().threads_by_tid.contains(tid))return file_fail(c,b,87,1);
    ret(c,b,0x04090409u,1);
}
void SetTimer(X86Context& c,std::uint8_t* b){
    const auto hwnd=arg(c,b,0),requested=arg(c,b,1),callback=arg(c,b,3),tid=sync_tid(c,b);
    if(hwnd&&!rt().hwnds.contains(hwnd))return file_fail(c,b,1400,4);
    if(callback&&!valid_buffer(callback,1))return file_fail(c,b,87,4);
    const auto interval=std::clamp(arg(c,b,2),10u,0x7fffffffu);
    u32 id=requested;
    if(!hwnd||!id){
        do {id=rt().gta_next_timer++;if(!id)id=rt().gta_next_timer++;}
        while(rt().gta_timers.contains({hwnd,id}));
    }
    rt().gta_timers[{hwnd,id}]={tid,callback,interval,std::chrono::steady_clock::now()+std::chrono::milliseconds(interval)};
    ret(c,b,id,4);
}
void KillTimer(X86Context& c,std::uint8_t* b){
    const auto hwnd=arg(c,b,0),id=arg(c,b,1);auto it=rt().gta_timers.find({hwnd,id});
    if(it==rt().gta_timers.end()||it->second.tid!=sync_tid(c,b))return ret(c,b,0,2);
    rt().gta_timers.erase(it);ret(c,b,1,2);
}
