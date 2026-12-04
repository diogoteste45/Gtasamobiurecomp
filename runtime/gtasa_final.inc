// Final Win32 import contracts. No simulated success for absent native backends.
void TerminateThread(X86Context& c,std::uint8_t* b){
    const auto handle=arg(c,b,0),code=arg(c,b,1),tid=sync_tid(c,b);
    auto target=thread_handle(handle);
    if(handle==0xfffffffeu||(target&&target->tid==tid)){
        if(!rt().spawn_thread)return file_fail(c,b,120,2);
        throw GuestThreadExit{code};
    }
    if(!target||target->signaled)return file_fail(c,b,6,2);
    if(!rt().spawn_thread||!rt().threads_by_tid.contains(target->tid))
        return file_fail(c,b,120,2);
    // The base scheduler is cooperative: only the active guest thread executes.
    // A noncurrent task is stopped at its existing scheduling boundary.
    std::lock_guard lock(rt().sync_mutex);
    target->exit_code=code;target->signaled=true;
    for(auto i=rt().tls_tebs.begin();i!=rt().tls_tebs.end();){
        if(valid_buffer(*i+0x24,4)&&cars_load32(b,*i+0x24)==target->tid)i=rt().tls_tebs.erase(i);
        else ++i;
    }
    rt().sync_cv.notify_all();ret(c,b,1,2);
}
void SetConsoleCtrlHandler(X86Context& c,std::uint8_t* b){
    const auto fn=arg(c,b,0);const bool add=arg(c,b,1)!=0;
    if(!fn){rt().gta_ignore_ctrl_c=add;return ret(c,b,1,2);}
    if(!valid_buffer(fn,1))return file_fail(c,b,87,2);
    auto& handlers=rt().gta_console_handlers;
    if(add){handlers.push_back(fn);return ret(c,b,1,2);}
    auto it=std::find(handlers.rbegin(),handlers.rend(),fn);
    if(it==handlers.rend())return file_fail(c,b,87,2);
    handlers.erase(std::next(it).base());ret(c,b,1,2);
}
void DialogBoxParamA(X86Context& c,std::uint8_t* b){
    const auto module=arg(c,b,0),templ=arg(c,b,1),parent=arg(c,b,2),proc=arg(c,b,3),param=arg(c,b,4);
    if((module&&module!=rt().image_base)||!templ||!valid_buffer(proc,1)||
       (parent&&!rt().hwnds.contains(parent)))return file_fail(c,b,87,5,0xffffffffu);
    if(templ>0xffffu){std::string name;if(!registry_string(b,templ,name)||name.empty())return file_fail(c,b,87,5,0xffffffffu);}
    // A real modal frontend must create controls, deliver messages and honor EndDialog.
    // No synthetic affirmative response or auto-dismissal is permitted.
    if(!rt().gta_dialog_backend){
        std::cerr<<"[GTA] DialogBoxParamA requires modal frontend, template=0x"<<std::hex<<templ<<std::dec<<"\n";
        return file_fail(c,b,120,5,0xffffffffu);
    }
    const auto result=rt().gta_dialog_backend(c,module,templ,parent,proc,param);
    ret(c,b,result,5);
}
void EndDialog(X86Context& c,std::uint8_t* b){
    auto it=rt().gta_dialogs.find(arg(c,b,0));
    if(it==rt().gta_dialogs.end()||it->second.ended)return file_fail(c,b,1400,2);
    it->second.result=arg(c,b,1);it->second.ended=true;ret(c,b,1,2);
}
void GetDlgItem(X86Context& c,std::uint8_t* b){
    const auto parent=arg(c,b,0),id=arg(c,b,1);
    auto it=rt().gta_dialogs.find(parent);
    if(it==rt().gta_dialogs.end())return file_fail(c,b,1400,2);
    auto control=it->second.controls.find(id);
    if(control==it->second.controls.end()||!rt().hwnds.contains(control->second))return ret(c,b,0,2);
    ret(c,b,control->second,2);
}
void DeleteObject(X86Context& c,std::uint8_t* b){
    const auto h=arg(c,b,0);auto it=rt().gta_gdi_objects.find(h);
    if(it==rt().gta_gdi_objects.end()||it->second.selected)return ret(c,b,0,1);
    if(!it->second.stock)rt().gta_gdi_objects.erase(it);
    ret(c,b,1,1);
}
void gta_di_initialize(X86Context& c,std::uint8_t* b){
    auto& o=di_obj(c,b);
    if(o.kind||arg(c,b,2)!=0x800u)return ret(c,b,di_invalid,3);
    if(!arg(c,b,1))return ret(c,b,di_invalid,3);
    if(rt().gta_di_uninitialized.erase(arg(c,b,0))==0)return ret(c,b,0,3);
    ret(c,b,0,3);
}
void CoCreateInstance(X86Context& c,std::uint8_t* b){
    const auto cls=arg(c,b,0),outer=arg(c,b,1),context=arg(c,b,2),iid=arg(c,b,3),out=arg(c,b,4);
    if(!valid_buffer(out,4))return ret(c,b,0x80004003u,5);
    cars_store32(b,out,0);
    if(!valid_buffer(cls,16)||!valid_buffer(iid,16))return ret(c,b,0x80070057u,5);
    if(!rt().gta_com_sta.contains(sync_tid(c,b)))return ret(c,b,0x800401f0u,5);
    if(outer)return ret(c,b,0x80040110u,5);
    constexpr InputGuid di_class{0xe4,0x09,0xe6,0x25,0x59,0xb2,0xcf,0x11,0xbf,0xc7,0x44,0x45,0x53,0x54,0,0};
    if(!(context&1u)||!di_guid(b,cls,di_class))return ret(c,b,0x80040154u,5);
    if(!di_guid(b,iid,di_factory_guid)&&!di_guid(b,iid,di_iunknown))return ret(c,b,0x80004002u,5);
    const auto g=di_make(0);if(!g)return ret(c,b,di_oom,5);
    rt().gta_di_uninitialized.insert(g);cars_store32(b,out,g);ret(c,b,0,5);
}
void DirectDrawCreateEx(X86Context& c,std::uint8_t* b){
    const auto guid=arg(c,b,0),out=arg(c,b,1),iid=arg(c,b,2),outer=arg(c,b,3);
    if(!valid_buffer(out,4))return ret(c,b,0x80070057u,4);
    cars_store32(b,out,0);
    if(outer)return ret(c,b,0x80040110u,4);
    if((guid&&guid>2&&!valid_buffer(guid,16))||!valid_buffer(iid,16))return ret(c,b,0x80070057u,4);
    // No fake DirectDraw COM object: D3D9 is not DirectDraw7.
    std::cerr<<"[GTA] DirectDrawCreateEx: DirectDraw backend unavailable\n";
    ret(c,b,0x80004001u,4);
}
void gta_eax_ordinal6(X86Context& c,std::uint8_t* b){
    // EAXDirectSoundCreate8 is stdcall with the same three arguments as DirectSoundCreate8.
    // Native PCM fallback only: no EAX environmental effects advertised.
    if(rt().trace)std::cerr<<"[EAX] DirectSound8 PCM fallback; environmental effects unavailable\n";
    DirectSoundCreate8(c,b);
}
