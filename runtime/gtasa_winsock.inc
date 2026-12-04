// Minimal PE32 Winsock bridge. Guest handles never expose host descriptors.
u32 gta_wsa_errno(int e){
    switch(e){
        case EINTR:return 10004;case EACCES:case EPERM:return 10013;case EFAULT:return 10014;
        case EINVAL:return 10022;case EMFILE:case ENFILE:return 10024;case EAGAIN:return 10035;
        case EINPROGRESS:return 10036;case EALREADY:return 10037;case ENOTSOCK:case EBADF:return 10038;
        case EDESTADDRREQ:return 10039;case EMSGSIZE:return 10040;case EPROTOTYPE:return 10041;
        case ENOPROTOOPT:return 10042;case EPROTONOSUPPORT:return 10043;case ESOCKTNOSUPPORT:return 10044;
        case EOPNOTSUPP:return 10045;case EAFNOSUPPORT:return 10047;case EADDRINUSE:return 10048;
        case EADDRNOTAVAIL:return 10049;case ENETDOWN:return 10050;case ENETUNREACH:return 10051;
        case ENETRESET:return 10052;case ECONNABORTED:return 10053;case ECONNRESET:case EPIPE:return 10054;
        case ENOBUFS:case ENOMEM:return 10055;case EISCONN:return 10056;case ENOTCONN:return 10057;
        case ETIMEDOUT:return 10060;case ECONNREFUSED:return 10061;case EHOSTUNREACH:return 10065;
        default:return 10022;
    }
}
void gta_wsa_fail(X86Context& c,std::uint8_t* b,u32 err,unsigned n,u32 value=0xffffffffu){
    rt().gta_wsa_errors[sync_tid(c,b)]=err;ret(c,b,value,n);
}
void WSAStartup(X86Context& c,std::uint8_t* b){
    const auto version=arg(c,b,0)&0xffffu,p=arg(c,b,1),major=version&255u,minor=version>>8;
    if(!valid_buffer(p,400))return ret(c,b,10014,2);
    if(major<1||(major==1&&minor<1))return ret(c,b,10092,2);
    if(rt().gta_wsa_refs==0xffffffffu)return ret(c,b,10055,2);
    std::memset(b+p,0,400);
    cars_store_n(b,p,major==1?0x101u:major==2?((std::min(minor,2u)<<8)|2u):0x202u,2);
    cars_store_n(b,p+2,0x202,2);
    constexpr char desc[]="Guest Winsock IPv4";constexpr char state[]="Running";
    std::memcpy(b+p+4,desc,sizeof(desc));std::memcpy(b+p+261,state,sizeof(state));
    ++rt().gta_wsa_refs;ret(c,b,0,2);
}
void WSAGetLastError(X86Context& c,std::uint8_t* b){
    ret(c,b,rt().gta_wsa_errors[sync_tid(c,b)],0);
}
void WSACleanup(X86Context& c,std::uint8_t* b){
    if(!rt().gta_wsa_refs)return gta_wsa_fail(c,b,10093,0);
    if(!--rt().gta_wsa_refs){rt().gta_sockets.clear();rt().gta_wsa_errors.clear();}
    ret(c,b,0,0);
}
void gta_socket(X86Context& c,std::uint8_t* b){
    if(!rt().gta_wsa_refs)return gta_wsa_fail(c,b,10093,3);
    const auto family=arg(c,b,0),type=arg(c,b,1),proto=arg(c,b,2);
    if(family!=2)return gta_wsa_fail(c,b,10047,3);
    if(type!=1&&type!=2)return gta_wsa_fail(c,b,10044,3);
    if(proto&&proto!=(type==1?6u:17u))return gta_wsa_fail(c,b,10043,3);
    const int fd=::socket(AF_INET,(type==1?SOCK_STREAM:SOCK_DGRAM)|SOCK_CLOEXEC,static_cast<int>(proto));
    if(fd<0)return gta_wsa_fail(c,b,gta_wsa_errno(errno),3);
    auto ptr=std::shared_ptr<int>(new int(fd),[](int* f){::close(*f);delete f;});
    // Bound blocking operations to avoid freezing the cooperative guest scheduler.
    struct timeval tv{2,0};
    if(::setsockopt(fd,SOL_SOCKET,SO_RCVTIMEO,&tv,sizeof(tv))||
       ::setsockopt(fd,SOL_SOCKET,SO_SNDTIMEO,&tv,sizeof(tv)))
        return gta_wsa_fail(c,b,gta_wsa_errno(errno),3);
    if(rt().gta_next_socket>=0x76000000u)return gta_wsa_fail(c,b,10024,3);
    const auto h=rt().gta_next_socket++;rt().gta_sockets.emplace(h,std::move(ptr));ret(c,b,h,3);
}
std::shared_ptr<int> gta_socket_handle(u32 h){
    auto it=rt().gta_sockets.find(h);return it==rt().gta_sockets.end()?nullptr:it->second;
}
void gta_closesocket(X86Context& c,std::uint8_t* b){
    if(!rt().gta_wsa_refs)return gta_wsa_fail(c,b,10093,1);
    if(!rt().gta_sockets.erase(arg(c,b,0)))return gta_wsa_fail(c,b,10038,1);
    ret(c,b,0,1);
}
void gta_connect(X86Context& c,std::uint8_t* b){
    if(!rt().gta_wsa_refs)return gta_wsa_fail(c,b,10093,3);
    auto fd=gta_socket_handle(arg(c,b,0));const auto p=arg(c,b,1),n=arg(c,b,2);
    if(!fd)return gta_wsa_fail(c,b,10038,3);
    if(n<16||!valid_buffer(p,16))return gta_wsa_fail(c,b,10014,3);
    if(cars_load_n(b,p,2)!=2)return gta_wsa_fail(c,b,10047,3);
    sockaddr_in addr{};addr.sin_family=AF_INET;
    std::memcpy(&addr.sin_port,b+p+2,2);std::memcpy(&addr.sin_addr,b+p+4,4);
    const int flags=fcntl(*fd,F_GETFL);
    if(flags<0||fcntl(*fd,F_SETFL,flags|O_NONBLOCK)<0)return gta_wsa_fail(c,b,gta_wsa_errno(errno),3);
    int err=0;
    if(::connect(*fd,reinterpret_cast<const sockaddr*>(&addr),sizeof(addr))<0){
        err=errno;
        if(err==EINPROGRESS){
            pollfd poller{*fd,POLLOUT,0};const int ready=::poll(&poller,1,2000);
            if(ready==0)err=ETIMEDOUT;
            else if(ready<0)err=errno;
            else {socklen_t len=sizeof(err);if(::getsockopt(*fd,SOL_SOCKET,SO_ERROR,&err,&len)<0)err=errno;}
        }
    }
    if(fcntl(*fd,F_SETFL,flags)<0&&!err)err=errno;
    if(err){if(err==ETIMEDOUT)::shutdown(*fd,SHUT_RDWR);return gta_wsa_fail(c,b,gta_wsa_errno(err),3);}
    ret(c,b,0,3);
}
void gta_socket_io(X86Context& c,std::uint8_t* b,bool sending){
    if(!rt().gta_wsa_refs)return gta_wsa_fail(c,b,10093,4);
    auto fd=gta_socket_handle(arg(c,b,0));const auto p=arg(c,b,1),n=arg(c,b,2),flags=arg(c,b,3);
    if(!fd)return gta_wsa_fail(c,b,10038,4);
    if(n>0x7fffffffu||!valid_buffer(p,n))return gta_wsa_fail(c,b,10014,4);
    if(flags&~(sending?1u:3u))return gta_wsa_fail(c,b,10045,4);
    const int f=(flags&1?MSG_OOB:0)|(flags&2?MSG_PEEK:0);
    const auto result=sending?::send(*fd,b+p,n,f|MSG_NOSIGNAL) : ::recv(*fd,b+p,n,f);
    if(result<0)return gta_wsa_fail(c,b,errno==EAGAIN?10060:gta_wsa_errno(errno),4);
    ret(c,b,static_cast<u32>(result),4);
}
void gta_send(X86Context& c,std::uint8_t* b){gta_socket_io(c,b,true);}
void gta_recv(X86Context& c,std::uint8_t* b){gta_socket_io(c,b,false);}
void gta_htons(X86Context& c,std::uint8_t* b){
    ret(c,b,htons(static_cast<std::uint16_t>(arg(c,b,0))),1);
}
void gta_inet_addr(X86Context& c,std::uint8_t* b){
    std::string s;in_addr addr{};
    if(!arg(c,b,0)||!registry_string(b,arg(c,b,0),s)||!inet_aton(s.c_str(),&addr))
        return ret(c,b,0xffffffffu,1);
    ret(c,b,addr.s_addr,1);
}
