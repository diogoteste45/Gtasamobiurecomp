// GTA Win32 extensions; no game-specific addresses.
void GetSystemDefaultLCID(X86Context& c,std::uint8_t* b){GetUserDefaultLCID(c,b);}
void lstrlenA(X86Context& c,std::uint8_t* b){
    std::string s; const auto p=arg(c,b,0);
    if(!p)return ret(c,b,0,1);
    if(!registry_string(b,p,s))return file_fail(c,b,87,1,0);
    ret(c,b,static_cast<u32>(s.size()),1);
}
void lstrcpyA(X86Context& c,std::uint8_t* b){
    const auto dst=arg(c,b,0),src=arg(c,b,1);std::string s;
    if(!dst||!src||!registry_string(b,src,s)||!valid_buffer(dst,s.size()+1))
        return file_fail(c,b,87,2,0);
    std::memcpy(b+dst,s.c_str(),s.size()+1);ret(c,b,dst,2);
}
void lstrcatA(X86Context& c,std::uint8_t* b){
    const auto dst=arg(c,b,0),src=arg(c,b,1);std::string first,second;
    if(!dst||!src||!registry_string(b,dst,first)||!registry_string(b,src,second)||
       !valid_buffer(dst,first.size()+second.size()+1))
        return file_fail(c,b,87,2,0);
    std::memcpy(b+dst+first.size(),second.c_str(),second.size()+1);ret(c,b,dst,2);
}
