/* Browser-only deterministic test, no Node.js or network. */
(function(){
"use strict";
const api=window.PortalOrderFacets;
const assert={equal(actual,expected){if(actual!==expected)throw Error("Expected "+expected+", got "+actual);}};
async function run(){
    let clock=0,id=0,timers=new Map(),requests=[],events=[];
    const controller=api.create({
        delay:350,timeout:15000,now:()=>clock,
        setTimer(fn,ms){timers.set(++id,{fn,at:clock+ms});return id;},
        clearTimer(key){timers.delete(key);},
        send(payload,signal){return new Promise((resolve,reject)=>requests.push({payload,signal,resolve,reject}));},
        onChange(view){events.push(view);}
    });
    async function advance(ms){
        const target=clock+ms;
        for(;;){
            const next=[...timers].filter(([,t])=>t.at<=target).sort((a,b)=>a[1].at-b[1].at)[0];
            if(!next)break;
            timers.delete(next[0]);clock=next[1].at;next[1].fn();await Promise.resolve();
        }
        clock=target;await Promise.resolve();await Promise.resolve();
    }
    const a={version:1,groups:["q"],filters:{q:"all"}},b={...a,filters:{q:"active"}};
    const response=n=>({version:1,page:"order_list",matched_count:n,facets:{q:{options:[{value:"all",count:n}]}}});
    const last=()=>events.at(-1);
    controller.update(a);controller.update(a);controller.refresh();controller.retry();
    await advance(349);assert.equal(requests.length,0);
    await advance(1);assert.equal(requests.length,1);
    requests[0].resolve(response(4));await advance(0);
    assert.equal(last().phase,"ready");assert.equal(last().receivedAt,350);assert.equal(timers.size,0);
    controller.update(a);await advance(60000);assert.equal(requests.length,1);
    controller.refresh();controller.refresh();assert.equal(last().receivedAt,null);
    await advance(350);assert.equal(requests.length,2);
    await advance(14999);assert.equal(last().phase,"loading");
    await advance(1);assert.equal(last().phase,"error");assert.equal(last().result,null);
    assert.equal(requests[1].signal.aborted,true);assert.equal(timers.size,0);
    requests[1].resolve(response(99));await advance(0);assert.equal(last().phase,"error");
    controller.update(a);await advance(1000);assert.equal(requests.length,2);
    controller.retry();controller.retry();await advance(350);assert.equal(requests.length,3);
    controller.update(b);assert.equal(requests[2].signal.aborted,true);await advance(350);
    assert.equal(requests.length,4);requests[2].reject(Error("late"));await advance(0);
    assert.equal(last().phase,"loading");requests[3].resolve(response(0));await advance(0);
    assert.equal(last().result.matched_count,0);assert.equal(last().phase,"ready");assert.equal(timers.size,0);
    controller.refresh();await advance(350);controller.clear();assert.equal(requests[4].signal.aborted,true);
    requests[4].resolve(response(100));await advance(20000);
    assert.equal(last().phase,"idle");assert.equal(last().receivedAt,null);assert.equal(timers.size,0);
    // The shared controller must accept only its configured page.
    const bazarEvents=[],bazar=api.create({page:"bazar_order_list",delay:0,timeout:15000,
        setTimer(fn,ms){timers.set(++id,{fn,at:clock+ms});return id;},clearTimer(key){timers.delete(key);},
        send:async()=>({version:1,page:"bazar_order_list",matched_count:0,facets:{completion:{options:[{value:"open",count:0}]}}}),
        onChange:view=>bazarEvents.push(view)});
    bazar.update({version:1,groups:["completion"]});await advance(0);
    assert.equal(bazarEvents.at(-1).phase,"ready");assert.equal(bazarEvents.at(-1).result.matched_count,0);
    document.getElementById("results").textContent="PASS facet controller: debounce, same-state dedup, refresh, timeout, late response, retry, supersession, zero, clear and no polling";
}
run().catch(error=>{document.getElementById("results").textContent="FAIL: "+error.message;console.error(error);});
})();
