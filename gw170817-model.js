"use strict";
// Evaluate only the 20 positive-frequency bins used in this experiment.
// Independent of the NumPy FFT in audits/gw170817/replay.py.
const GW170817 = (() => {
  const N=1024, offsets=[-16,-8,-4,0,4,8,16];
  const bins=Array.from({length:20},(_,j)=>{
    const a=2*Math.PI*(20+j)/N;
    return {cos:Float64Array.from({length:N},(_,i)=>Math.cos(a*i)),
            sin:Float64Array.from({length:N},(_,i)=>Math.sin(a*i))};
  });
  function measure(x, power, bridge=false) {
    if (x.length!==N || ![0,2,4].includes(power)) throw RangeError("Invalid window");
    const y=Float64Array.from(x);
    if (bridge) {
      const slope=(x[N-1]-x[0])/(N-1);
      for (let i=0;i<N;i++) y[i]-=x[0]+slope*i;
    }
    const mean=y.reduce((a,b)=>a+b,0)/N;
    let norm=0, sum=0;
    for (let i=0;i<N;i++) {
      const w=power===0?1:Math.sin(Math.PI*i/N)**power;
      y[i]=(y[i]-mean)*w;
      norm+=w*w;
    }
    for (const {cos,sin} of bins) {
      let re=0, im=0;
      for (let i=0;i<N;i++) {
        re+=cos[i]*y[i];
        im-=sin[i]*y[i];
      }
      sum+=re*re+im*im;
    }
    return 2*sum/(N*norm);
  }
  function examine(data,site,power,bridge=false) {
    if (!["H1","L1"].includes(site) || data.rate!==4096 || data.gpsSecond!==1187008881 ||
        data.firstSample!==1081 || JSON.stringify(data.offsets)!==JSON.stringify(offsets))
      throw RangeError("Unexpected detector or sample grid");
    const {v1,v2}=data[site];
    const values=offsets.map((_,j)=>{
      const a=v1.samples[j], b=v2.samples[j];
      if (a.length!==N || b.length!==N) throw RangeError("Missing samples");
      const p=measure(a.map((v,i)=>v-b[i]),power,bridge);
      if (!(p>0 && Number.isFinite(p))) throw RangeError("Invalid power");
      return p;
    });
    const control=Math.max(...values.filter((_,j)=>j!==3));
    return {offsets:[...offsets],values,control,ratio:values[3]/control};
  }
  function gate(data) {
    const samples=data.L1.v2.samples[3];
    const core=samples.filter((_,i)=>Math.abs(1000*(i+data.firstSample)-389*data.rate)<=100*data.rate);
    return {count:core.length,nonzero:core.filter(x=>x!==0).length};
  }
  return {measure,examine,gate};
})();
if (typeof module!=="undefined") module.exports=GW170817;
