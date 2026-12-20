// Uchiyama et al. (2019), Table 4. See audits/pairs/ for assumptions and proof.
// Node: node web/research/research-pairs.js overlap|filter|shift > synthetic.csv
(() => {
  "use strict";
  const unit = 10000000000n;
  const modes = ["overlap", "filter", "shift"];
  // Count, then four-decimal fields in publication order. CI columns are half-widths.
  const printed = [
    [1192, 432, 866, 7650, 8877, 425, 573, 68, 743],
    [702, 466, 838, 8825, 10477, 414, 405, 74, 694],
    [1889, 437, 839, 8266, 9611, 295, 486, 49, 715]
  ];
  // Synthetic micro-unit centres. Tiny symmetric offsets make every pair distinct.
  function block(...seeds) {
    return seeds.flatMap(([k,x,y]) => Array.from({length:k}, (_,i) =>
      [BigInt(x)*10000n + BigInt(2*i-k+1), BigInt(y)*10000n]));
  }
  const a = block([593,25884,79741], [297,224589,356162], [297,224589,153282]);
  const b = block([348,2969,42400], [174,251668,393379], [174,251668,209286], [1,251668,301333]);
  const shared = block([2,75379,418545], [1,252496,687264], [1,252496,465706], [1,252496,576485]);

  function reflect(rows) {
    const twice = [0,1].map(j => {
      const total = rows.reduce((s,p) => s + 2n*p[j], 0n), n = BigInt(rows.length);
      if (total % n) throw Error("Reflection would require rounding");
      return total / n;
    });
    return rows.map(([x,y]) => [twice[0]-x, twice[1]-y]);
  }
  function samples(mode) {
    if (!modes.includes(mode)) throw Error("Choose overlap, filter or shift");
    const day = a.concat(mode === "filter" ? reflect(shared) : shared);
    const night = b.concat(shared);
    const union = a.concat(b,shared);
    const combined = mode === "shift" ? union.map(([x,y]) => [x-3000000n,y-3000000n]) : union;
    return [day, night, combined];
  }
  // A certificate for the open rounding cell. No floating-point tolerance or tie rule.
  function field(top, bottom, root, target) {
    const lo = BigInt(2*target-1), hi = BigInt(2*target+1);
    if (bottom <= 0n || top < 0n || lo <= 0n) throw Error("Unexpected sign");
    const z = top * (root ? 20000n**2n : 20000n);
    const match = (root ? lo*lo : lo)*bottom < z && z < (root ? hi*hi : hi)*bottom;
    const ratio = Number(top)/Number(bottom);
    return {value:root ? Math.sqrt(ratio) : ratio, match};
  }
  function statistics(rows, target) {
    const n = BigInt(rows.length);
    let sx=0n, sy=0n, xx=0n, xy=0n, yy=0n;
    for (const [x,y] of rows) {
      sx+=x; sy+=y; xx+=x*x; xy+=x*y; yy+=y*y;
    }
    const X=n*xx-sx*sx, Y=n*yy-sy*sy, C=n*xy-sx*sy, det=X*Y-C*C;
    // X,Y,C are n times the centred sums, in integer units.
    // Approximate 95% half-widths use the fixed multiplier 1.96 = 49/25.
    const w=49n**2n*det, d=25n**2n*(n-2n)*X*X;
    const fields = [
      field(sy-sx,n*unit,false,target[1]),
      field(xx+yy-2n*xy,n*unit*unit,true,target[2]),
      field(C*C,X*Y,true,target[3]),
      field(C,X,false,target[4]),
      field(w,d,true,target[5]),
      field(sy*X-sx*C,n*unit*X,false,target[6]),
      field(w*xx,d*n*unit*unit,true,target[7]),
      field(det,n*n*X*unit*unit,true,target[8])
    ];
    return {n,sx,sy,xx,xy,yy,fields};
  }
  function replay(mode) {
    const rows = samples(mode);
    const stats = rows.map((set,i) => statistics(set,printed[i]));
    const difference = key => stats[0][key] + stats[1][key] - stats[2][key];
    const n=difference("n"), s=difference("sx"), q=difference("xx");
    const residual=n*q-s*s;
    const night = new Set(rows[1].map(String));
    const overlap = rows[0].filter(pair => night.has(String(pair))).length;
    return {stats, overlap, residual, scatter:Number(residual)/Number(n*unit*unit)};
  }
  const decimal = x => (x/unit) + "." + String(x%unit).padStart(10,"0");
  function csv(mode) {
    const lines=["scenario,group,x_POM02,y_HSRL"];
    samples(mode).forEach((rows,i) => {
      const group=["Sun","Moon","Combined"][i];
      for (const [x,y] of rows) lines.push([mode,group,decimal(x),decimal(y)].join(","));
    });
    return lines.join("\n") + "\n";
  }
  const api = {modes, printed, replay, csv};
  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
    if (require.main === module) process.stdout.write(csv(process.argv[2]));
  } else window.PairAudit = api;
})();
