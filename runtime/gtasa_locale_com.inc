// XP-compatible en-US date/time formatting, and guest COM apartment state.
void gta_format_datetime(X86Context& c,std::uint8_t* b,bool date){
    const auto lcid=arg(c,b,0),flags=arg(c,b,1),p=arg(c,b,2),fmt=arg(c,b,3),out=arg(c,b,4);
    const auto cap=static_cast<std::int32_t>(arg(c,b,5));
    if(!supported_locale(lcid)||lcid==0x7f||cap<0)return file_fail(c,b,87,6);
    const u32 supported=date?0x80000003u:0x8000000fu;
    if((flags&~supported)||(date&&(flags&3u)==3u)||(fmt&&(flags&0xfu)))return file_fail(c,b,1004,6);
    int year,month,day,hour,minute,second;
    if(p){
        if(!valid_buffer(p,16))return file_fail(c,b,87,6);
        year=cars_load_n(b,p,2);month=cars_load_n(b,p+2,2);day=cars_load_n(b,p+6,2);
        hour=cars_load_n(b,p+8,2);minute=cars_load_n(b,p+10,2);second=cars_load_n(b,p+12,2);
    }else{
        const auto now=std::chrono::system_clock::to_time_t(std::chrono::system_clock::now());
        std::tm t{};if(!localtime_r(&now,&t))return file_fail(c,b,87,6);
        year=t.tm_year+1900;month=t.tm_mon+1;day=t.tm_mday;
        hour=t.tm_hour;minute=t.tm_min;second=t.tm_sec;
    }
    using namespace std::chrono;
    const year_month_day ymd{std::chrono::year{year},std::chrono::month{static_cast<unsigned>(month)},std::chrono::day{static_cast<unsigned>(day)}};
    if((date&&(year<1601||year>9999||!ymd.ok()))||(!date&&(hour>23||minute>59||second>59)))
        return file_fail(c,b,87,6);
    std::string pattern;
    if(fmt){if(!registry_string(b,fmt,pattern))return file_fail(c,b,87,6);}
    else if(date)pattern=(flags&2u)?"dddd, MMMM d, yyyy":"M/d/yyyy";
    else {
        pattern=(flags&8u)?"HH":"h";
        if(!(flags&1u)){pattern+=":mm";if(!(flags&2u))pattern+=":ss";}
        if(!(flags&4u)&&!(flags&8u))pattern+=" tt";
    }
    static constexpr const char* months[]={"January","February","March","April","May","June","July","August","September","October","November","December"};
    static constexpr const char* days[]={"Sunday","Monday","Tuesday","Wednesday","Thursday","Friday","Saturday"};
    auto num=[](int v,unsigned width){
        auto s=std::to_string(v);if(s.size()<width)s.insert(0,width-s.size(),'0');return s;
    };
    std::string result;bool quoted=false;
    for(std::size_t i=0;i<pattern.size();){
        const char ch=pattern[i];
        if(ch=='\''){
            if(i+1<pattern.size()&&pattern[i+1]=='\''){result+='\'';i+=2;continue;}
            quoted=!quoted;++i;continue;
        }
        if(quoted){result+=ch;++i;continue;}
        std::size_t j=i+1;while(j<pattern.size()&&pattern[j]==ch)++j;
        const auto n=static_cast<unsigned>(j-i);
        if(date&&ch=='d'){
            if(n<=2)result+=num(day,n);
            else {auto s=std::string(days[weekday{sys_days{ymd}}.c_encoding()]);result+=n==3?s.substr(0,3):s;}
        }else if(date&&ch=='M'){
            if(n<=2)result+=num(month,n);
            else {auto s=std::string(months[month-1]);result+=n==3?s.substr(0,3):s;}
        }else if(date&&ch=='y'){
            result+=n<=2?num(year%100,n):num(year,std::min(n,4u));
        }else if(!date&&(ch=='h'||ch=='H'||ch=='m'||ch=='s')){
            const auto v=ch=='h'?(hour%12?hour%12:12):ch=='H'?hour:ch=='m'?minute:second;
            result+=num(v,std::min(n,2u));
        }else if(!date&&ch=='t'){
            result+=hour<12?(n==1?"A":"AM"):(n==1?"P":"PM");
        }else result.append(pattern,i,j-i);
        i=j;
    }
    if(quoted)return file_fail(c,b,87,6);
    const auto need=static_cast<u32>(result.size()+1);
    if(!cap)return ret(c,b,need,6);
    if(static_cast<u32>(cap)<need)return file_fail(c,b,122,6);
    if(!valid_buffer(out,need))return file_fail(c,b,87,6);
    std::memcpy(b+out,result.c_str(),need);ret(c,b,need,6);
}
void GetDateFormatA(X86Context& c,std::uint8_t* b){gta_format_datetime(c,b,true);}
void GetTimeFormatA(X86Context& c,std::uint8_t* b){gta_format_datetime(c,b,false);}
void CoInitialize(X86Context& c,std::uint8_t* b){
    if(arg(c,b,0))return ret(c,b,0x80070057u,1);
    auto& refs=rt().gta_com_sta[sync_tid(c,b)];
    if(refs==0xffffffffu)return ret(c,b,0x8007000eu,1);
    ret(c,b,refs++?1u:0u,1);
}
void CoUninitialize(X86Context& c,std::uint8_t* b){
    auto it=rt().gta_com_sta.find(sync_tid(c,b));
    if(it!=rt().gta_com_sta.end()&&!--it->second)rt().gta_com_sta.erase(it);
    ret(c,b,0,0);
}
void FatalAppExitA(X86Context& c,std::uint8_t* b){
    std::string msg;
    if(!registry_string(b,arg(c,b,1),msg))msg="<invalid guest message>";
    std::cerr<<"[FATAL APP EXIT] "<<msg<<"\n";
    throw GuestExit{1};
}
