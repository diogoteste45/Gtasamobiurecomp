#if defined(CARS_GTA_VORBIS)
    // Test real Ogg decoding, x86 cdecl stack and x87 double returns.
    std::ifstream ogg("build/gta-test.ogg",std::ios::binary);
    std::vector<std::uint8_t> ogg_bytes((std::istreambuf_iterator<char>(ogg)),{});
    assert(!ogg_bytes.empty());
    std::size_t ogg_pos=0;unsigned ogg_closed=0;
    runtime.guest_callback_cdecl=[&](X86Context&,u32 fn,std::span<const u32> a)->u32{
        if(fn==0x11000){
            assert(a.size()==4&&a[3]==0x77&&a[1]);
            const auto count=std::min<std::size_t>(a[2],(ogg_bytes.size()-ogg_pos)/a[1]);
            std::memcpy(b+a[0],ogg_bytes.data()+ogg_pos,count*a[1]);ogg_pos+=count*a[1];return count;
        }
        if(fn==0x11004){
            assert(a.size()==4&&a[0]==0x77);
            const auto off=std::bit_cast<std::int64_t>(std::uint64_t(a[1])|(std::uint64_t(a[2])<<32));
            const auto base=a[3]==0?0ll:a[3]==1?static_cast<std::int64_t>(ogg_pos):static_cast<std::int64_t>(ogg_bytes.size());
            if(off< -base||off>static_cast<std::int64_t>(ogg_bytes.size())-base)return 0xffffffffu;
            ogg_pos=base+off;return 0;
        }
        if(fn==0x11008){++ogg_closed;return 0;}
        assert(fn==0x1100c);return static_cast<u32>(ogg_pos);
    };
    auto vinvoke=[&](const char* name,std::initializer_list<u32> args){
        ctx.esp=64;cars_store32(b,64,0x12345678);unsigned i=0;
        for(auto v:args)cars_store32(b,68+4*i++,v);
        runtime.exports.at(std::string("vorbisfile.dll!")+name)(ctx,b);
        assert(ctx.esp==68&&ctx.eip_atual==0x12345678);return ctx.eax;
    };
    constexpr u32 vfkey=0x10900;
    assert(vinvoke("ov_open_callbacks",{0x77,vfkey,0,0,0x11000,0x11004,0x11008,0x1100c})==0);
    const auto vi=vinvoke("ov_info",{vfkey,0xffffffffu});
    assert(vi&&cars_load32(b,vi+4)==1&&cars_load32(b,vi+8)==22050);
    vinvoke("ov_time_total",{vfkey,0xffffffffu});
    const auto duration=cars_x87_to_double(cars_x87_get(ctx,0));cars_x87_pop(ctx);
    assert(duration>0.1&&duration<0.4);
    const auto decoded=vinvoke("ov_read",{vfkey,0x10000,1024,0,2,1,0x10800});
    assert(decoded>0&&decoded<=1024);
    vinvoke("ov_time_tell",{vfkey});assert(cars_x87_to_double(cars_x87_get(ctx,0))>0);cars_x87_pop(ctx);
    assert(vinvoke("ov_time_seek",{vfkey,0,0})==0);
    assert(vinvoke("ov_clear",{vfkey})==0&&ogg_closed==1&&runtime.gta_vorbis.empty());
    runtime.guest_callback_cdecl={};
#endif
