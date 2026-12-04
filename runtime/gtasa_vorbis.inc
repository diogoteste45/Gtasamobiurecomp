#if defined(CARS_GTA_VORBIS)
// Keep native OggVorbis_File out of guest memory (LP64 differs from PE32).
// Callbacks use the guest cdecl ABI and a mapped bounce buffer.
struct GtaVorbis {
    OggVorbis_File vf{};
    X86Context* active=nullptr;
    u32 source=0,read=0,seek=0,close=0,tell=0,scratch=0;
    bool opened=false;
    std::exception_ptr failure;
    ~GtaVorbis(){if(opened)ov_clear(&vf);}
    u32 invoke(u32 fn,std::span<const u32> args,u32 error){
        if(!active||!fn||failure)return error;
        try{return rt().guest_callback_cdecl(*active,fn,args);}
        catch(...){failure=std::current_exception();return error;}
    }
};
constexpr u32 gta_vorbis_chunk=4096;
void gta_vorbis_check(GtaVorbis& s){
    if(s.failure){auto e=std::exchange(s.failure,{});std::rethrow_exception(e);}
}
size_t gta_ov_read_cb(void* ptr,size_t size,size_t nmemb,void* user){
    auto& s=*static_cast<GtaVorbis*>(user);
    if(!size||!nmemb||size>gta_vorbis_chunk)return 0;
    size_t done=0;
    while(done<nmemb){
        const auto n=static_cast<u32>(std::min(nmemb-done,gta_vorbis_chunk/size));
        const std::array<u32,4> args{s.scratch,static_cast<u32>(size),n,s.source};
        const auto got=s.invoke(s.read,args,0);
        if(got>n)return done;
        std::memcpy(static_cast<char*>(ptr)+done*size,rt().base+s.scratch,got*size);
        done+=got;if(got<n)break;
    }return done;
}
int gta_ov_seek_cb(void* user,ogg_int64_t offset,int whence){
    auto& s=*static_cast<GtaVorbis*>(user);const auto v=static_cast<std::uint64_t>(offset);
    const std::array<u32,4> args{s.source,static_cast<u32>(v),static_cast<u32>(v>>32),static_cast<u32>(whence)};
    return static_cast<std::int32_t>(s.invoke(s.seek,args,0xffffffffu));
}
int gta_ov_close_cb(void* user){
    auto& s=*static_cast<GtaVorbis*>(user);const std::array<u32,1> args{s.source};
    return s.active?static_cast<std::int32_t>(s.invoke(s.close,args,0xffffffffu)):0;
}
long gta_ov_tell_cb(void* user){
    auto& s=*static_cast<GtaVorbis*>(user);const std::array<u32,1> args{s.source};
    return static_cast<std::int32_t>(s.invoke(s.tell,args,0xffffffffu));
}
struct GtaVorbisScope{
    GtaVorbis& s;
    GtaVorbisScope(GtaVorbis& state,X86Context& c):s(state){
        if(s.active)throw std::runtime_error("Vorbis reentrant use of one stream");
        s.active=&c;
    }
    ~GtaVorbisScope(){s.active=nullptr;}
};
std::shared_ptr<GtaVorbis> gta_vorbis(u32 key){
    auto it=rt().gta_vorbis.find(key);
    return it==rt().gta_vorbis.end()?nullptr:std::static_pointer_cast<GtaVorbis>(it->second);
}
void gta_vorbis_free(GtaVorbis& s){
    auto it=rt().heap_blocks.find(s.scratch);
    if(it!=rt().heap_blocks.end())heap_erase_block(it);
    s.scratch=0;
}
void gta_ov_open_callbacks(X86Context& c,std::uint8_t* b){
    const auto source=arg(c,b,0),key=arg(c,b,1),initial=arg(c,b,2),bytes=arg(c,b,3);
    const auto rd=arg(c,b,4),sk=arg(c,b,5),cl=arg(c,b,6),tl=arg(c,b,7);
    if(!valid_buffer(key,4)||rt().gta_vorbis.contains(key)||!rt().guest_callback_cdecl||
       !valid_buffer(rd,1)||(sk&&!valid_buffer(sk,1))||(cl&&!valid_buffer(cl,1))||
       (tl&&!valid_buffer(tl,1))||bytes>0x7fffffffu||!valid_buffer(initial,bytes))
        return ret(c,b,static_cast<u32>(OV_EINVAL),0);
    const auto capacity=heap_capacity(gta_vorbis_chunk+32);
    const auto scratch=heap_has_room(Runtime::process_heap,capacity)?find_heap_gap(capacity):0;
    if(!scratch||!valid_buffer(scratch,capacity))return ret(c,b,static_cast<u32>(OV_EFAULT),0);
    auto s=std::make_shared<GtaVorbis>();s->source=source;s->read=rd;s->seek=sk;s->close=cl;s->tell=tl;s->scratch=scratch;
    heap_insert_block(scratch,Runtime::HeapBlock{Runtime::process_heap,capacity,gta_vorbis_chunk+32});
    const ov_callbacks cb{gta_ov_read_cb,sk?gta_ov_seek_cb:nullptr,cl?gta_ov_close_cb:nullptr,tl?gta_ov_tell_cb:nullptr};
    int result;
    {
        GtaVorbisScope scope(*s,c);
        result=ov_open_callbacks(s.get(),&s->vf,initial?reinterpret_cast<char*>(b+initial):nullptr,static_cast<long>(bytes),cb);
        s->opened=result==0;
    }
    if(s->failure||result){if(s->opened){ov_clear(&s->vf);s->opened=false;}gta_vorbis_free(*s);gta_vorbis_check(*s);return ret(c,b,static_cast<u32>(result),0);}
    rt().gta_vorbis.emplace(key,s);ret(c,b,0,0);
}
void gta_ov_clear(X86Context& c,std::uint8_t* b){
    const auto key=arg(c,b,0);auto s=gta_vorbis(key);
    if(!s)return ret(c,b,static_cast<u32>(OV_EINVAL),0);
    int result;{GtaVorbisScope scope(*s,c);result=ov_clear(&s->vf);s->opened=false;}
    gta_vorbis_free(*s);rt().gta_vorbis.erase(key);gta_vorbis_check(*s);ret(c,b,static_cast<u32>(result),0);
}
void gta_ov_read(X86Context& c,std::uint8_t* b){
    auto s=gta_vorbis(arg(c,b,0));const auto p=arg(c,b,1),len=arg(c,b,2),endian=arg(c,b,3),word=arg(c,b,4),sign=arg(c,b,5),section=arg(c,b,6);
    if(!s||len>0x7fffffffu||!valid_buffer(p,len)||(section&&!valid_buffer(section,4))||endian>1||(word!=1&&word!=2)||sign>1)
        return ret(c,b,static_cast<u32>(OV_EINVAL),0);
    int bitstream=0;long result;
    {GtaVorbisScope scope(*s,c);result=ov_read(&s->vf,reinterpret_cast<char*>(b+p),static_cast<int>(len),endian,word,sign,&bitstream);}
    gta_vorbis_check(*s);if(section&&result>0)cars_store32(b,section,bitstream);
    ret(c,b,static_cast<u32>(result),0);
}
void gta_ov_info(X86Context& c,std::uint8_t* b){
    auto s=gta_vorbis(arg(c,b,0));if(!s)return ret(c,b,0,0);
    auto* info=ov_info(&s->vf,static_cast<std::int32_t>(arg(c,b,1)));
    if(!info)return ret(c,b,0,0);
    const auto p=s->scratch+gta_vorbis_chunk;
    const u32 fields[]={static_cast<u32>(info->version),static_cast<u32>(info->channels),static_cast<u32>(info->rate),
        static_cast<u32>(info->bitrate_upper),static_cast<u32>(info->bitrate_nominal),static_cast<u32>(info->bitrate_lower),
        static_cast<u32>(info->bitrate_window),0};
    for(unsigned i=0;i<8;++i)cars_store32(b,p+4*i,fields[i]);ret(c,b,p,0);
}
void gta_ov_time(X86Context& c,std::uint8_t* b,bool total){
    auto s=gta_vorbis(arg(c,b,0));double result=OV_EINVAL;
    if(s){GtaVorbisScope scope(*s,c);result=total?ov_time_total(&s->vf,static_cast<std::int32_t>(arg(c,b,1))):ov_time_tell(&s->vf);gta_vorbis_check(*s);}
    cars_x87_push(c,cars_x87_from_double(result));ret(c,b,0,0);
}
void gta_ov_time_total(X86Context& c,std::uint8_t* b){gta_ov_time(c,b,true);}
void gta_ov_time_tell(X86Context& c,std::uint8_t* b){gta_ov_time(c,b,false);}
void gta_ov_time_seek(X86Context& c,std::uint8_t* b){
    auto s=gta_vorbis(arg(c,b,0));if(!s)return ret(c,b,static_cast<u32>(OV_EINVAL),0);
    const auto raw=std::uint64_t(arg(c,b,1))|(std::uint64_t(arg(c,b,2))<<32);
    int result;{GtaVorbisScope scope(*s,c);result=ov_time_seek(&s->vf,std::bit_cast<double>(raw));}
    gta_vorbis_check(*s);ret(c,b,static_cast<u32>(result),0);
}
#endif
