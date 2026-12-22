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
  function checkGrid(data) {
    if (data?.rate!==4096 || data.gpsSecond!==1187008881 || data.firstSample!==1081 ||
        !Array.isArray(data.offsets) || data.offsets.length!==offsets.length ||
        !offsets.every((t,i)=>Object.hasOwn(data.offsets,i) && data.offsets[i]===t))
      throw RangeError("Unexpected sample grid");
  }
  function checkWindow(x) {
    if (!(Array.isArray(x) || ArrayBuffer.isView(x)) || x.length!==N)
      throw RangeError("Expected a 1024-sample window");
  }
  function windows(data, site, version) {
    const rows=data[site]?.[version]?.samples;
    if (!Array.isArray(rows) || rows.length!==offsets.length)
      throw RangeError("Expected seven sample windows");
    for (let j=0;j<offsets.length;j++) {
      if (!Object.hasOwn(rows,j)) throw RangeError("Missing sample window");
      checkWindow(rows[j]);
    }
    return rows;
  }
  function sample(row, i) {
    const value=row[i];
    if (!Object.hasOwn(row,i) || !Number.isFinite(value))
      throw RangeError("Expected a finite numeric sample at index "+i);
    return value;
  }
  function measure(x, power, bridge=false) {
    checkWindow(x);
    return windowPower(x,power,bridge);
  }
  function windowPower(x, power, bridge, other) {
    if (![0,2,4].includes(power) || typeof bridge!=="boolean") throw RangeError("Invalid window settings");
    // Validate before subtraction or conversion to float, both of which coerce null to zero.
    const y=new Float64Array(N);
    for (let i=0;i<N;i++) y[i]=sample(x,i)-(other ? sample(other,i) : 0);
    if (bridge) {
      const first=y[0], slope=(y[N-1]-first)/(N-1);
      for (let i=0;i<N;i++) y[i]-=first+slope*i;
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
    if (!["H1","L1"].includes(site)) throw RangeError("Unexpected detector");
    checkGrid(data);
    const v1=windows(data,site,"v1"), v2=windows(data,site,"v2");
    const values=offsets.map((_,j)=>{
      const p=windowPower(v1[j],power,bridge,v2[j]);
      if (!(p>0 && Number.isFinite(p))) throw RangeError("Invalid power");
      return p;
    });
    const control=Math.max(...values.filter((_,j)=>j!==3));
    return {offsets:[...offsets],values,control,ratio:values[3]/control};
  }
  function gate(data) {
    checkGrid(data);
    const rows=windows(data,"L1","v2");
    let count=0, nonzero=0;
    for (let j=0;j<rows.length;j++) for (let i=0;i<N;i++) {
      const value=sample(rows[j],i);
      if (j===3 && Math.abs(1000*(i+data.firstSample)-389*data.rate)<=100*data.rate) {
        count++;
        if (value!==0) nonzero++;
      }
    }
    return {count,nonzero};
  }
  return {measure,examine,gate};
})();
if (typeof module!=="undefined") module.exports=GW170817;
