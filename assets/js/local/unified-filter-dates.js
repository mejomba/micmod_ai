/* Civil-day presets. No UTC conversion of local midnight or browser timezone.
 * The portal uses Asia/Tehran; callers may supply a different civil date.
 * Endpoints are inclusive, next N excludes today, last N includes today.
 */
(function(root){
    "use strict";
    const pad=n=>String(n).padStart(2,"0");
    function parse(value){
        if(!/^\d{4}-\d{2}-\d{2}$/.test(value))throw Error("Invalid ISO date");
        const [y,m,d]=value.split("-").map(Number),dt=new Date(Date.UTC(y,m-1,d));
        if(dt.getUTCFullYear()!==y||dt.getUTCMonth()+1!==m||dt.getUTCDate()!==d)throw Error("Invalid ISO date");
        return dt;
    }
    const format=d=>[d.getUTCFullYear(),pad(d.getUTCMonth()+1),pad(d.getUTCDate())].join("-");
    function shift(value,n){const dt=parse(value);dt.setUTCDate(dt.getUTCDate()+n);return format(dt)}
    function today(now=new Date(),zone="Asia/Tehran"){
        const parts=new Intl.DateTimeFormat("en-CA",{timeZone:zone,calendar:"gregory",numberingSystem:"latn",year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(now);
        const p=Object.fromEntries(parts.map(x=>[x.type,x.value]));return p.year+"-"+p.month+"-"+p.day;
    }
    function range(key,day,mode="gregorian",jalali){
        const dt=parse(day),y=dt.getUTCFullYear(),m=dt.getUTCMonth()+1;
        switch(key){
            case "today":return [day,day];
            case "yesterday":return [shift(day,-1),shift(day,-1)];
            case "last7":return [shift(day,-6),day];
            case "last30":return [shift(day,-29),day];
            case "next3":return [shift(day,1),shift(day,3)];
            case "next7":return [shift(day,1),shift(day,7)];
            case "week":{const offset=(dt.getUTCDay()+(mode==="jalali"?1:6))%7;const first=shift(day,-offset);return [first,shift(first,6)];}
            case "month":case "previous_month":case "year":{
                let first,next;
                if(mode==="jalali"){
                    const j=jalali&&jalali.persian(day);if(!j)throw Error("Unsupported Jalali date");
                    const monthStart=(year,month)=>{const index=year*12+month-1;return jalali.iso(Math.floor(index/12),((index%12)+12)%12+1,1)};
                    if(key==="year"){first=monthStart(j.jy,1);next=monthStart(j.jy+1,1)}
                    else if(key==="month"){first=monthStart(j.jy,j.jm);next=monthStart(j.jy,j.jm+1)}
                    else{first=monthStart(j.jy,j.jm-1);next=monthStart(j.jy,j.jm)}
                }else if(key==="year"){first=format(new Date(Date.UTC(y,0,1)));next=format(new Date(Date.UTC(y+1,0,1)))}
                else{const index=m-1+(key==="previous_month"?-1:0);first=format(new Date(Date.UTC(y,index,1)));next=format(new Date(Date.UTC(y,index+1,1)))}
                return [first,shift(next,-1)];
            }
            default:throw Error("Unknown date preset");
        }
    }
    root.PortalFilterDates=Object.freeze({today,range,shift});
})(window);
