// PE resource loader: mapped original image only, no host DLL loading.
struct GtaResourceKey {bool named=false;u32 id=0;std::u16string name;};
bool gta_resource_key(std::uint8_t* b,u32 p,bool wide,GtaResourceKey& key){
    if(p<=0xffffu){key.id=p;return true;}
    key.named=true;
    for(unsigned i=0;i<32767;++i){
        const unsigned stride=wide?2:1;const auto a=std::uint64_t(p)+i*stride;
        if(a+stride>0x100000000ull||!valid_buffer(static_cast<u32>(a),stride))return false;
        auto ch=wide?cars_load_n(b,static_cast<u32>(a),2):ansi_to_utf16(b[a]);
        if(!ch)return true;
        key.name.push_back(static_cast<char16_t>(ch));
    }
    return false;
}
void gta_find_resource(X86Context& c,std::uint8_t* b,bool wide){
    const auto mod=arg(c,b,0),base=rt().image_base,size=rt().image_size;
    GtaResourceKey name,type;
    if(!gta_resource_key(b,arg(c,b,1),wide,name)||!gta_resource_key(b,arg(c,b,2),wide,type))
        return file_fail(c,b,87,3);
    auto image=[&](std::uint64_t o,std::uint64_t n){
        return o<=size&&n<=size-o&&std::uint64_t(base)+o+n<=0x100000000ull&&valid_buffer(base+static_cast<u32>(o),static_cast<std::size_t>(n));};
    auto w=[&](u32 o){return cars_load_n(b,base+o,2);};
    auto d=[&](u32 o){return cars_load32(b,base+o);};
    if(!base||(mod&&mod!=base)||!image(0,64)||w(0)!=0x5a4d)return file_fail(c,b,1812,3);
    const auto pe=d(0x3c);
    if(!image(pe,144)||d(pe)!=0x4550||w(pe+24)!=0x10b||w(pe+20)<120||d(pe+116)<3)
        return file_fail(c,b,1812,3);
    const auto root=d(pe+136),len=d(pe+140);
    if(!root||len<16||!image(root,len))return file_fail(c,b,1812,3);
    auto span=[&](u32 o,u32 n){return o<=len&&n<=len-o;};
    auto equal=[](char16_t a,char16_t z){auto fold=[](char16_t x){return x>=u'a'&&x<=u'z'?x-32:x;};return fold(a)==fold(z);};
    auto child=[&](u32 dir,const GtaResourceKey& key,bool lang)->std::optional<u32>{
        if(!span(dir,16))return {};
        const u32 count=w(root+dir+12)+w(root+dir+14);
        if(!span(dir+16,count*8))return {};
        std::optional<u32> fallback,english;
        for(u32 i=0;i<count;++i){
            const auto p=root+dir+16+8*i,n=d(p),v=d(p+4);
            if(n&0x80000000u){
                if(!key.named||lang)continue;
                const auto off=n&0x7fffffffu;
                if(!span(off,2))continue;
                const auto chars=w(root+off);
                if(chars!=key.name.size()||!span(off+2,chars*2))continue;
                bool match=true;for(u32 j=0;j<chars;++j)if(!equal(w(root+off+2+2*j),key.name[j])){match=false;break;}
                if(match)return v;
            }else if(!key.named){
                if(n==key.id)return v;
                if(lang){if(n==0x409)english=v;if(!fallback)fallback=v;}
            }
        }
        return english?english:fallback;
    };
    auto t=child(0,type,false);
    if(!t||!(*t&0x80000000u))return file_fail(c,b,1813,3);
    auto item=child(*t&0x7fffffffu,name,false);
    if(!item||!(*item&0x80000000u))return file_fail(c,b,1814,3);
    auto leaf=child(*item&0x7fffffffu,GtaResourceKey{},true);
    if(!leaf||(*leaf&0x80000000u)||!span(*leaf,16))return file_fail(c,b,1815,3);
    const auto data=d(root+*leaf),bytes=d(root+*leaf+4);
    if(!image(data,bytes))return file_fail(c,b,1812,3);
    const auto handle=base+root+*leaf;
    rt().gta_resources[handle]={base+data,bytes};
    ret(c,b,handle,3);
}
void FindResourceA(X86Context& c,std::uint8_t* b){gta_find_resource(c,b,false);}
void FindResourceW(X86Context& c,std::uint8_t* b){gta_find_resource(c,b,true);}
void LoadResource(X86Context& c,std::uint8_t* b){
    const auto mod=arg(c,b,0),h=arg(c,b,1);
    auto it=rt().gta_resources.find(h);
    if((mod&&mod!=rt().image_base)||it==rt().gta_resources.end()||!valid_buffer(it->second.first,it->second.second))
        return file_fail(c,b,1812,2);
    // HGLOBAL is an opaque resource handle, not an allocated heap object.
    rt().gta_loaded_resources.insert(h);ret(c,b,h,2);
}
void LockResource(X86Context& c,std::uint8_t* b){
    const auto h=arg(c,b,0);auto it=rt().gta_resources.find(h);
    if(!rt().gta_loaded_resources.contains(h)||it==rt().gta_resources.end()||!valid_buffer(it->second.first,it->second.second))
        return ret(c,b,0,1);
    ret(c,b,it->second.first,1);
}
void SizeofResource(X86Context& c,std::uint8_t* b){
    const auto mod=arg(c,b,0);auto it=rt().gta_resources.find(arg(c,b,1));
    if((mod&&mod!=rt().image_base)||it==rt().gta_resources.end())return file_fail(c,b,1812,2);
    ret(c,b,it->second.second,2);
}
void SetCapture(X86Context& c,std::uint8_t* b){
    const auto hwnd=arg(c,b,0);
    if(!rt().hwnds.contains(hwnd))return file_fail(c,b,1400,1);
    const auto old=rt().gta_capture;rt().gta_capture=hwnd;ret(c,b,old,1);
}
void ReleaseCapture(X86Context& c,std::uint8_t* b){
    rt().gta_capture=0;ret(c,b,1,0);
}
void SetFocus(X86Context& c,std::uint8_t* b){
    const auto hwnd=arg(c,b,0);
    if(hwnd&&!rt().hwnds.contains(hwnd))return file_fail(c,b,1400,1);
    const auto old=rt().gta_focus;
    if(old==hwnd)return ret(c,b,old,1);
    if(rt().guest_callback){
        auto send=[&](u32 h,u32 msg,u32 other){
            auto it=rt().window_procs.find(h);
            if(it!=rt().window_procs.end()&&it->second){const std::array<u32,4> args{h,msg,other,0};rt().guest_callback(c,it->second,args);}
        };
        rt().gta_focus=hwnd;send(old,8,hwnd);send(hwnd,7,old);
    }else {
        if((old&&rt().window_procs[old])||(hwnd&&rt().window_procs[hwnd]))return file_fail(c,b,120,1);
        rt().gta_focus=hwnd;
    }
    ret(c,b,old,1);
}
void SetForegroundWindow(X86Context& c,std::uint8_t* b){
    const auto hwnd=arg(c,b,0);
    if(!rt().hwnds.contains(hwnd))return file_fail(c,b,1400,1);
    // One isolated guest desktop; Android retains actual OS focus.
    rt().gta_foreground=hwnd;ret(c,b,1,1);
}
