// Post-merger binary neutron star (BNS) disk-mass benchmark model.
// Embeds the 119 non-NaN M_disk simulations from Nedora et al. (2021)
// (Zenodo 10.5281/zenodo.4283517, CC-BY-4.0, summary_table.csv)
// and evaluates the 6 printed SR expressions in Darc et al. (arXiv:2511.08784v1)
// plus the sign-flipped Eq. (15)+ diagnostic and 3 literature baselines.
(() => {
  "use strict";
  const hasOwn = (obj, key) => Object.prototype.hasOwnProperty.call(obj, key);

  const DATASET_META = Object.freeze({
    source: "Nedora et al. (2021), Class. Quantum Grav. 39, 015008",
    doi: "10.5281/zenodo.4283517",
    csvSha256: "0c623e197803c2f894d4ad5c1759b3aef95860dce2565a45107a3eab3321ff1e",
    paperArxiv: "2511.08784v1",
    paperUrl: "https://arxiv.org/abs/2511.08784v1",
    count: 119,
    convention: "Star 1 is the lighter star (M1 <= M2, C1 <= C2 when monotonic in EOS, q recomputed as M1 / M2 <= 1); M_disk in solar masses."
  });

  const CALIBRATION_PROXY_PROVENANCE = Object.freeze({
    proxy_56_63: Object.freeze({
      calibration_count: 56,
      remaining_count: 63,
      composition: "26 Radice:2018pdn(LK) + 8 Radice:2018pdn(M0) + 22 Kiuchi:2019lls",
      rationale: "Matches Darc et al. (arXiv:2511.08784v1) Section 2's stated 56-simulation calibration count."
    }),
    proxy_48_71: Object.freeze({
      calibration_count: 48,
      remaining_count: 71,
      composition: "26 Radice:2018pdn(LK) + 22 Kiuchi:2019lls (excludes 8 Radice:2018pdn(M0) neutrino-absorption runs)",
      rationale: "Reflects Krüger & Foucart (2020, pp. 2-3), who explicitly excluded neutrino-heating simulations from Radice and described 57 simulations, together with Nedora et al. (2021)'s distinction between M0/M1 neutrino-absorption runs and leakage-only runs."
    }),
    moved_m0_count: 8,
    conflict_summary: "The 56-row proxy (26 Radice LK + 8 Radice M0 + 22 Kiuchi) matches Darc et al. Section 2's stated 56-simulation calibration count, whereas Krüger & Foucart (2020, pp. 2-3) explicitly excluded neutrino-heating simulations from Radice and described 57 simulations, and Nedora et al. (2021) distinguish M0/M1 neutrino-absorption runs from leakage-only runs (giving the 48-row M0-excluded proxy). Moving those 8 M0 rows into the remaining set flips remaining-set R^2 from -0.0819 to +0.0162 for Eq. (11) and from -0.0224 to +0.0708 for Eq. (15)+.",
    manuscript_availability: "The exact training-split membership and evaluation scripts are not included in the cited manuscript (arXiv:2511.08784v1); both 56/63 and 48/71 partitions are source-key proxy reconstructions."
  });

  // Tuple order: [id, q, M1, M2, C1, C2, lambda_tilde, M_disk, group]
  // group: 2 = Radice:2018pdn(LK) or Kiuchi:2019lls (n=48);
  //        1 = Radice:2018pdn(M0) (n=8);
  //        0 = remaining Nedora21 rows (n=63).
  const RAW_119 = [
    ["BLh_M13641364_M0_LK",1,1.364,1.364,0.162009902718476,0.162009902718476,541.701860792951,0.166486817944122,0],
    ["BLh_M13641364_M0",1,1.365,1.365,0.16212867830698,0.16212867830698,541.701860792951,0.209004517295398,0],
    ["BLh_M12591482_M0_LK",0.849527665317139,1.259,1.482,0.148887613324882,0.177250362576514,539.451897554643,0.183504317093778,0],
    ["BLh_M11841581_M0_LK",0.7488931056293485,1.184,1.581,0.139665511348034,0.190343426022815,539.150372118267,0.19211098845199,0],
    ["BLh_M11461635_M0_LK",0.7009174311926605,1.146,1.635,0.135060591716582,0.197855734756025,540.176880439507,0.265352063844384,0],
    ["BLh_M11041699_M0_LK",0.6497939964685109,1.104,1.699,0.129957317612353,0.206951226021836,543.969760952235,0.307516857429787,0],
    ["BLh_M10651772_M0_LK",0.6010158013544018,1.065,1.772,0.125249681140683,0.217576088216802,538.414873718055,0.288530117010803,0],
    ["BLh_M10201856_M0",0.5495689655172413,1.02,1.856,0.119837852304679,0.230915510537876,532.954895637367,0.097585980780423,0],
    ["BLh_M10201856_M0_LK",0.5495689655172413,1.02,1.856,0.119837852304679,0.230915510537876,532.954895637367,0.170260149445822,0],
    ["DD2_M13641364_M0",1,1.364,1.364,0.152494871185453,0.152494871185453,853.830187855059,0.153505985154693,0],
    ["DD2_M13641364_M0_LK",1,1.364,1.364,0.152494871185453,0.152494871185453,853.830187855059,0.111221484737975,0],
    ["DD2_M14971245_M0",0.8323313293253173,1.246,1.497,0.13974729004164,0.166997759439391,847.176049212022,0.261330405801655,0],
    ["DD2_M15091235_M0_LK",0.8184227965540094,1.235,1.509,0.138569618653502,0.168308324313538,846.955753642944,0.209102625103831,0],
    ["DD2_M11461635_M0_LK",0.7009174311926605,1.146,1.635,0.128955061289992,0.182170201441424,820.144589858081,0.303654981801864,0],
    ["LS220_M13641364_M0_LK",1,1.364,1.364,0.158360903159239,0.158360903159239,715.420099128656,0.072664626370197,0],
    ["LS220_M13641364_M0",1,1.364,1.364,0.158360903159239,0.158360903159239,715.420099128656,0.072006555584974,0],
    ["LS220_M14001330_M0",0.9500000000000001,1.33,1.4,0.154137988012499,0.162768220207877,715.204228371003,0.072717887349427,0],
    ["LS220_M14351298_M0",0.9045296167247386,1.298,1.435,0.150308741312372,0.16714516828347,717.637109012536,0.094729167642072,0],
    ["LS220_M14691268_M0_LK",0.8631722260040844,1.268,1.469,0.146714477966245,0.171472438649583,714.644445434978,0.127629934344441,0],
    ["LS220_M11461635_M0_LK",0.7009174311926605,1.146,1.635,0.132179255690912,0.193460016801049,710.811546257118,0.177803266909905,0],
    ["LS220_M10651772_M0_LK",0.6010158013544018,1.065,1.772,0.122819686851119,0.213544022932028,707.228444527819,0.068401402801278,0],
    ["SFHo_M13641364_M0_LK",1,1.364,1.364,0.169125486358989,0.169125486358989,413.665534795926,3.00952566368862e-05,0],
    ["SFHo_M13641364_M0",1,1.364,1.364,0.169125486358989,0.169125486358989,413.665534795926,0.018550733311039,0],
    ["SFHo_M14521283_M0",0.8836088154269972,1.283,1.452,0.158725425634319,0.180736378468686,412.537890614385,0.04587369962309,0],
    ["SFHo_M11461635_M0_LK",0.7009174311926605,1.146,1.635,0.141302789693965,0.205716908037428,414.517875212227,0.236334092449397,0],
    ["SFHo_M16351146_M0_LK",0.7009174311926605,1.146,1.635,0.141302789693965,0.205716908037428,414.517875212227,0.13372722061144,0],
    ["SFHo_M10651772_M0_LK",0.6010158013544018,1.065,1.772,0.131150586548713,0.225981987681408,408.740229598111,0.177288172773724,0],
    ["SLy4_M13641364_M0",1,1.364,1.364,0.171086248008979,0.171086248008979,402.267882343068,0.071042259248417,0],
    ["SLy4_M14521283_M0",0.8836088154269972,1.283,1.452,0.160381317345681,0.182852162755287,402.49910301015,0.163858141545697,0],
    ["SLy4_M11461635_M0_LK",0.7009174311926605,1.146,1.635,0.142661420718318,0.208665658273109,399.889197578552,0.188731688540429,0],
    ["SLy4_M10651772_M0_LK",0.6010158013544018,1.065,1.772,0.132282875797484,0.229659001854418,397.790629823297,0.137975506135664,0],
    ["D144144",1,1.44,1.44,0.161,0.161,591.940633707865,0.1,0],
    ["D12132",0.9090909090909091,1.2,1.32,0.134,0.147,1301.81751099046,0.12,0],
    ["D12144",0.8333333333333334,1.2,1.44,0.134,0.161,1003.26666598297,0.17,0],
    ["D12156",0.7692307692307692,1.2,1.56,0.134,0.173,813.450212029459,0.221,0],
    ["L144144",1,1.44,1.44,0.175,0.175,340.802464896074,0.043,0],
    ["L12132",0.9090909090909091,1.2,1.32,0.146,0.161,787.279222514915,0.121,0],
    ["L12144",0.8333333333333334,1.2,1.44,0.146,0.175,616.635954410428,0.164,0],
    ["L12156",0.7692307692307692,1.2,1.56,0.146,0.191,480.494077743003,0.193,0],
    ["S12132",0.9090909090909091,1.2,1.32,0.148,0.163,662.491433851814,0.121,0],
    ["S12144",0.8333333333333334,1.2,1.44,0.148,0.179,505.235106662032,0.164,0],
    ["S12156",0.7692307692307692,1.2,1.56,0.148,0.195,395.188468596727,0.179,0],
    ["BHBlp_M135135_M0",1,1.35,1.35,0.15103,0.15103,848.044957999892,0.1275,1],
    ["BHBlp_M140120_M0",0.8571428571428572,1.2,1.4,0.13477,0.15646,1057.59523096822,0.2256,1],
    ["DD2_M135135_M0",1,1.35,1.35,0.15103,0.15103,848.044957999892,0.1616,1],
    ["DD2_M140120_M0",0.8571428571428572,1.2,1.4,0.13477,0.15646,1057.59523096822,0.1948,1],
    ["LS220_M135135_M0",1,1.35,1.35,0.15686,0.15686,683.764650054587,0.0906,1],
    ["LS220_M140120_M0",0.8571428571428572,1.2,1.4,0.13872,0.16308,893.436162642197,0.2338,1],
    ["SFHo_M135135_M0",1,1.35,1.35,0.1675,0.1675,416.185826350486,0.0123,1],
    ["SFHo_M140120_M0",0.8571428571428572,1.2,1.4,0.14824,0.17405,538.206929183586,0.1565,1],
    ["BHBlp_M135135_LK",1,1.35,1.35,0.15103,0.15103,848.044957999892,0.1445,2],
    ["BHBlp_M140120_LK",0.8571428571428572,1.2,1.4,0.13477,0.15646,1057.59523096822,0.2074,2],
    ["BHBlp_M140140_LK",1,1.4,1.4,0.15646,0.15646,690.630096309075,0.0705,2],
    ["BHBlp_M144139_LK",0.9652777777777778,1.39,1.44,0.15538,0.16083,650.209372648612,0.0828,2],
    ["BHBlp_M150150_LK",1,1.5,1.5,0.16739,0.16739,462.552233111546,0.0193,2],
    ["BHBlp_M160160_LK",1,1.6,1.6,0.17841,0.17841,313.053198761784,0.0009,2],
    ["DD2_M135135_LK",1,1.35,1.35,0.15103,0.15103,848.044957999892,0.1569,2],
    ["DD2_M140120_LK",0.8571428571428572,1.2,1.4,0.13477,0.15646,1057.59523096822,0.1926,2],
    ["DD2_M140140_LK",1,1.4,1.4,0.15646,0.15646,690.630096309075,0.1236,2],
    ["DD2_M144139_LK",0.9652777777777778,1.39,1.44,0.15538,0.16083,650.209372648612,0.144,2],
    ["DD2_M150150_LK",1,1.5,1.5,0.16739,0.16739,462.552233111546,0.167,2],
    ["DD2_M160160_LK",1,1.6,1.6,0.17841,0.17841,313.053198761784,0.0196,2],
    ["LS220_M120120_LK",1,1.2,1.2,0.13872,0.13872,1439.01909740288,0.1743,2],
    ["LS220_M135135_LK",1,1.35,1.35,0.15686,0.15686,683.764650054587,0.0725,2],
    ["LS220_M140120_LK",0.8571428571428572,1.2,1.4,0.13872,0.16308,893.436162642197,0.2282,2],
    ["LS220_M140140_LK",1,1.4,1.4,0.16308,0.16308,536.067089144578,0.0458,2],
    ["LS220_M144139_LK",0.9652777777777778,1.39,1.44,0.16182,0.16811,499.261044023471,0.0391,2],
    ["LS220_M145145_LK",1,1.45,1.45,0.1694,0.1694,420.747694430098,0.0205,2],
    ["LS220_M150150_LK",1,1.5,1.5,0.17586,0.17586,330.155394892613,0.0016,2],
    ["LS220_M160160_LK",1,1.6,1.6,0.18926,0.18926,202.340141807509,0.0007,2],
    ["LS220_M171171_LK",1,1.71,1.71,0.205,0.205,116.005875248749,0.0006,2],
    ["SFHo_M135135_LK",1,1.35,1.35,0.1675,0.1675,416.185826350486,0.0623,2],
    ["SFHo_M140120_LK",0.8571428571428572,1.2,1.4,0.14824,0.17405,538.206929183586,0.1173,2],
    ["SFHo_M140140_LK",1,1.4,1.4,0.17405,0.17405,328.900717069208,0.0001,2],
    ["SFHo_M144139_LK",0.9652777777777778,1.39,1.44,0.17271,0.17935,307.020572385404,0.0009,2],
    ["SFHo_M146146_LK",1,1.46,1.46,0.18202,0.18202,248.481777233841,0.0002,2],
    ["G3.765_P34.1_1.000",1,1.375,1.375,0.195,0.195,208.0,0.001,2],
    ["G3.765_P34.1_0.774",0.7741935483870968,1.2,1.55,0.172,0.219,218.0,0.023,2],
    ["G3.887_P34.1_1.000",1,1.375,1.375,0.194,0.194,221.0,0.001,2],
    ["G3.887_P34.1_0.774",0.7741935483870968,1.2,1.55,0.171,0.171,230.0,0.029,2],
    ["G4.007_P34.1_1.000",1,1.375,1.375,0.193,0.193,232.0,0.0027,2],
    ["G3.446_P34.2_1.000",1,1.375,1.375,0.191,0.191,232.0,0.001,2],
    ["G3.446_P34.2_0.774",0.7741935483870968,1.2,1.55,0.168,0.215,245.0,0.036,2],
    ["G3.568_P34.2_1.000",1,1.375,1.375,0.19,0.19,247.0,0.001,2],
    ["G3.568_P34.2_0.774",0.7741935483870968,1.2,1.55,0.167,0.213,259.0,0.038,2],
    ["G3.687_P34.2_1.000",1,1.375,1.375,0.189,0.189,260.0,0.0078,2],
    ["G3.132_P34.3_1.000",1,1.375,1.375,0.185,0.185,272.0,0.001,2],
    ["G3.252_P34.3_1.000",1,1.375,1.375,0.184,0.184,288.0,0.0019,2],
    ["G3.132_P34.3_0.774",0.7741935483870968,1.2,1.55,0.161,0.209,290.0,0.063,2],
    ["G3.370_P34.3_1.000",1,1.375,1.375,0.183,0.183,303.0,0.031,2],
    ["G3.252_P34.3_0.774",0.7741935483870968,1.2,1.55,0.161,0.207,305.0,0.12,2],
    ["G2.825_P34.4_1.000",1,1.375,1.375,0.176,0.176,345.0,0.018,2],
    ["G2.942_P34.4_1.000",1,1.375,1.375,0.176,0.176,362.0,0.016,2],
    ["G2.825_P34.4_0.774",0.7741935483870968,1.2,1.55,0.153,0.2,373.0,0.087,2],
    ["G2.942_P34.4_0.774",0.7741935483870968,1.2,1.55,0.153,0.199,387.0,0.12,2],
    ["G2.528_P34.5_1.000",1,1.375,1.375,0.163,0.163,508.0,0.053,2],
    ["G2.640_P34.5_1.000",1,1.375,1.375,0.164,0.164,516.0,0.12,2],
    ["G2.528_P34.5_0.774",0.7741935483870968,1.2,1.55,0.14,0.188,558.0,0.16,2],
    ["ALF2-137137-R2s",1,1.375,1.375,0.164,0.164,659.430878098405,0.2,0],
    ["H4-137137-R2s",1,1.375,1.375,0.15,0.15,992.71744110475,0.23,0],
    ["SLy-137137-R2s",1,1.375,1.375,0.177,0.177,366.204284720571,0.23,0],
    ["ALF2-122153-R2s",0.8002619515389653,1.222,1.527,0.147,0.182,671.778950521599,0.23,0],
    ["SLy-122153-R2s",0.8002619515389653,1.222,1.527,0.157,0.198,385.496639846453,0.2,0],
    ["ALF2-110165-R2b",0.6666666666666667,1.1,1.65,0.134,0.197,698.931755694347,0.2,0],
    ["H4-110165-R2s",0.6666666666666667,1.1,1.65,0.121,0.182,1099.36516243231,0.26,0],
    ["SLy-110165-R2b",0.6654545454545455,1.098,1.65,0.142,0.215,429.846041268757,0.14,0],
    ["ALF2-117175-R2b",0.6668571428571429,1.167,1.75,0.141,0.21,1726.2753113169,0.2,0],
    ["H4-117175-R2s",0.6668571428571429,1.167,1.75,0.128,0.195,769.460636617073,0.26,0],
    ["SLy-117175-R2b",0.6668571428571429,1.167,1.75,0.15,0.23,294.472973944534,0.14,0],
    ["ALF2-100175-R2",0.5714285714285714,1.0,1.75,0.123,0.21,731.946718443106,0.26,0],
    ["SLy-100175-R2b",0.5714285714285714,1.0,1.75,0.129,0.23,480.556405929933,0.18,0],
    ["H4-135135-R2n",1,1.35,1.35,0.147,0.147,1107.0,0.085,0],
    ["ALF2-135135-R2n",1,1.35,1.35,0.161,0.161,728.0,0.211,0],
    ["SLy-135135-R2n",1,1.35,1.35,0.174,0.174,420.0,0.096,0],
    ["SLy-125145-R2n2",0.8620689655172414,1.25,1.45,0.161,0.187,424.0,0.111,0],
    ["SFHo-135-135h",1,1.35,1.35,0.167350683274021,0.167350683274021,422.557415572954,0.05,0],
    ["SFHo-133-137h",0.9708029197080291,1.33,1.37,0.16477906049026,0.169956015757166,422.898820573013,0.06,0],
    ["SFHo-130-140h",0.9285714285714287,1.3,1.4,0.160888375767012,0.173861003448276,424.377260799728,0.09,0],
    ["SFHo-125-145h",0.8620689655172414,1.25,1.45,0.154500505904397,0.180523718874241,430.924445873685,0.12,0]
  ];

  const DATA = Object.freeze(RAW_119.map((tuple, index) => Object.freeze({
    index,
    id: tuple[0],
    q: tuple[1],
    M1: tuple[2],
    M2: tuple[3],
    C1: tuple[4],
    C2: tuple[5],
    lambda_tilde: tuple[6],
    M_disk: tuple[7],
    group: tuple[8]
  })));

  const DATA_C1_MIN = DATA.reduce((min, row) => (row.C1 < min ? row.C1 : min), Infinity);
  const DATA_C1_MAX = DATA.reduce((max, row) => (row.C1 > max ? row.C1 : max), -Infinity);

  const EQ11_CUSP = Object.freeze({
    a: 0.1126,
    b: 0.6026,
    c: 0.0177,
    cLeft: 1126 / 6203,
    cLeftExact: "1126/6203",
    cMin: 1126 / 6026,
    cMinExact: "1126/6026",
    cMinReduced: "563/3013",
    cRight: 1126 / 5849,
    cRightExact: "1126/5849",
    minValue: -0.0177,
    slopeMag: 9078169 / 2815000,
    slopeMagExact: "9078169/2815000",
    pole005: Math.abs(0.1126 / 0.05 - 0.6026) - 0.0177,
    pole004: Math.abs(0.1126 / 0.04 - 0.6026) - 0.0177,
    buchdahl: Math.abs(0.1126 / (4 / 9) - 0.6026) - 0.0177,
    schwarzschild: Math.abs(0.1126 / 0.5 - 0.6026) - 0.0177
  });

  function requirePositive(value, name) {
    if (typeof value !== "number" || !Number.isFinite(value) || value <= 0) {
      throw new RangeError(`Expected finite positive ${name}, received ${String(value)}`);
    }
    return value;
  }

  function requireNonNegative(value, name) {
    if (typeof value !== "number" || !Number.isFinite(value) || value < 0) {
      throw new RangeError(`Expected finite non-negative ${name}, received ${String(value)}`);
    }
    return value;
  }

  function requireFiniteOutput(value, context) {
    if (typeof value !== "number" || !Number.isFinite(value)) {
      throw new RangeError(`Non-finite output for ${context}: ${String(value)}`);
    }
    return value;
  }

  function requireBoolean(value, name) {
    if (typeof value !== "boolean") {
      throw new RangeError(`Expected boolean ${name}, received ${String(value)}`);
    }
    return value;
  }

  function validateMassOrdering(row) {
    let expectedQ = null;
    if (row.M1 !== undefined && row.M1 !== null && row.M2 !== undefined && row.M2 !== null) {
      const m1 = requirePositive(row.M1, "M1");
      const m2 = requirePositive(row.M2, "M2");
      if (m1 > m2) {
        throw new RangeError(`Lighter-star ordering requires M1 <= M2 (received M1=${m1}, M2=${m2})`);
      }
      expectedQ = m1 / m2;
    }
    if (row.q !== undefined) {
      const q = requirePositive(row.q, "q");
      if (q > 1) {
        throw new RangeError(`Mass ratio q must satisfy 0 < q <= 1 (received q=${q})`);
      }
      if (expectedQ !== null && Math.abs(q - expectedQ) > 1e-9) {
        throw new RangeError(`Inconsistent mass ratio q=${q} for M1=${row.M1}, M2=${row.M2} (expected M1/M2=${expectedQ})`);
      }
    }
    return expectedQ !== null ? expectedQ : row.q;
  }

  const MODELS = Object.freeze([
    Object.freeze({
      id: "eq-3",
      paperName: "PyOperon",
      eqLabel: "Eq. (3)",
      category: "sr",
      complexity: 9,
      dependence: "C₁",
      predictors: Object.freeze(["C1"]),
      formulaText: "0.118824 − 0.142985 · sin(sin(40.896317 · C₁))",
      table1: Object.freeze({mse: 0.002697, mae: 0.035435, r2: 0.611964, bic: -660.945373, comp: 9}),
      fn: row => {
        const c1 = requirePositive(row.C1, "C1");
        return 0.118824 - 0.142985 * Math.sin(Math.sin(40.896317 * c1));
      }
    }),
    Object.freeze({
      id: "eq-11",
      paperName: "PySR_Free_Core",
      eqLabel: "Eq. (11)",
      category: "sr",
      complexity: 8,
      dependence: "C₁",
      predictors: Object.freeze(["C1"]),
      formulaText: "|0.1126 / C₁ − 0.6026| − 0.0177",
      table1: Object.freeze({mse: 0.003340, mae: 0.038944, r2: 0.520834, bic: -640.621426, comp: 8}),
      fn: row => {
        const c1 = requirePositive(row.C1, "C1");
        const landmark = matchProbeLandmark(c1);
        if (landmark === "zero-lo" || landmark === "zero-hi") return 0;
        return Math.abs(0.1126 / c1 - 0.6026) - 0.0177;
      }
    }),
    Object.freeze({
      id: "eq-12",
      paperName: "PySR_Free_Ext",
      eqLabel: "Eq. (12)",
      category: "sr",
      complexity: 9,
      dependence: "C₁, M₁",
      predictors: Object.freeze(["C1", "M1"]),
      formulaText: "max(M₁(0.1750 − C₁), 0.00136) / 0.2308",
      table1: Object.freeze({mse: 0.002751, mae: 0.035714, r2: 0.604268, bic: -658.608259, comp: 9}),
      fn: row => {
        const m1 = requirePositive(row.M1, "M1");
        const c1 = requirePositive(row.C1, "C1");
        return Math.max(m1 * (0.1750 - c1), 0.00136) / 0.2308;
      }
    }),
    Object.freeze({
      id: "eq-13",
      paperName: "PySR_Free_All",
      eqLabel: "Eq. (13)",
      category: "sr",
      complexity: 8,
      dependence: "C₁",
      predictors: Object.freeze(["C1"]),
      formulaText: "tanh(max(0.00622, (0.1763 − C₁) / 0.1920))",
      table1: Object.freeze({mse: 0.003029, mae: 0.036696, r2: 0.564164, bic: -651.900268, comp: 8}),
      fn: row => {
        const c1 = requirePositive(row.C1, "C1");
        return Math.tanh(Math.max(0.00622, (0.1763 - c1) / 0.1920));
      }
    }),
    Object.freeze({
      id: "eq-14",
      paperName: "PySR_Free_M12",
      eqLabel: "Eq. (14)",
      category: "sr",
      complexity: 13,
      dependence: "M₁, M₂, Λ̃",
      predictors: Object.freeze(["M1", "M2", "lambda_tilde"]),
      formulaText: "min(0.2676, 0.0006162 · Λ̃ / M₁³) − 0.1508 / M₂³",
      table1: Object.freeze({mse: 0.002789, mae: 0.037436, r2: 0.598510, bic: -637.772776, comp: 13}),
      // Precondition: star 1 is the lighter star (M1 <= M2, q = M1 / M2 <= 1);
      // Eq. (14) is asymmetric in (M1, M2), so swapping masses changes the prediction.
      fn: row => {
        const m1 = requirePositive(row.M1, "M1");
        const m2 = requirePositive(row.M2, "M2");
        if (m1 > m2) {
          throw new RangeError(`Lighter-star ordering requires M1 <= M2 (received M1=${m1}, M2=${m2})`);
        }
        const lam = requirePositive(row.lambda_tilde, "lambda_tilde");
        return Math.min(0.2676, (0.0006162 * lam) / (m1 * m1 * m1)) - 0.1508 / (m2 * m2 * m2);
      }
    }),
    Object.freeze({
      id: "eq-15",
      paperName: "PySR_Template_LLM",
      eqLabel: "Eq. (15) printed",
      category: "sr",
      complexity: 20,
      dependence: "C₁, M₂",
      predictors: Object.freeze(["C1", "M2"]),
      formulaText: "18170.047 C₁^(6.911347) − 6.031138 e^C₁ − 0.02342195 M₂ − 0.017214041 × 432.73465 − 0.3142357",
      table1: Object.freeze({mse: 0.003156, mae: 0.037854, r2: 0.545986, bic: -589.732988, comp: 20}),
      fn: row => {
        const c1 = requirePositive(row.C1, "C1");
        const m2 = requirePositive(row.M2, "M2");
        return (
          18170.047 * Math.pow(c1, 6.911347) -
          6.031138 * Math.exp(c1) -
          0.02342195 * m2 -
          0.017214041 * 432.73465 -
          0.3142357
        );
      }
    }),
    Object.freeze({
      id: "eq-15+",
      paperName: "PySR_Template_LLM (+)",
      eqLabel: "Eq. (15)+ sign-flip",
      category: "diagnostic",
      complexity: 20,
      dependence: "C₁, M₂",
      predictors: Object.freeze(["C1", "M2"]),
      formulaText: "18170.047 C₁^(6.911347) − 6.031138 e^C₁ − 0.02342195 M₂ + 0.017214041 × 432.73465 − 0.3142357",
      table1: Object.freeze({mse: 0.003156, mae: 0.037854, r2: 0.545986, bic: -589.732988, comp: 20}),
      isDiagnostic: true,
      fn: row => {
        const c1 = requirePositive(row.C1, "C1");
        const m2 = requirePositive(row.M2, "M2");
        return (
          18170.047 * Math.pow(c1, 6.911347) -
          6.031138 * Math.exp(c1) -
          0.02342195 * m2 +
          0.017214041 * 432.73465 -
          0.3142357
        );
      }
    }),
    Object.freeze({
      id: "lund25",
      paperName: "Lund25",
      eqLabel: "Eq. (10)",
      category: "literature",
      complexity: 12,
      dependence: "C₁",
      predictors: Object.freeze(["C1"]),
      formulaText: "10^(−1.27 · tanh(68.01 · C₁ − 11.72) − 1.98)",
      table1: Object.freeze({mse: 0.002910, mae: 0.036369, r2: 0.581383, bic: -637.580875, comp: 12}),
      fn: row => {
        const c1 = requirePositive(row.C1, "C1");
        return Math.pow(10, -1.27 * Math.tanh(68.01 * c1 - 11.72) - 1.98);
      }
    }),
    Object.freeze({
      id: "kruger20",
      paperName: "Krüger20",
      eqLabel: "Eq. (6)",
      category: "literature",
      complexity: 15,
      dependence: "C₁, M₁",
      predictors: Object.freeze(["C1", "M1"]),
      formulaText: "M₁ · max(5×10⁻⁴, max(0, −8.1324 C₁ + 1.4820)^1.7784)",
      table1: Object.freeze({mse: 0.003665, mae: 0.039238, r2: 0.472704, bic: -595.777066, comp: 15}),
      disclosedInnerClamp: true,
      fn: row => {
        const m1 = requirePositive(row.M1, "M1");
        const c1 = requirePositive(row.C1, "C1");
        // Disclosed real-valued implementation convention supported by Krüger & Foucart (2020)
        // p. 3's physical no-disk discussion (not explicitly printed inside Eq. 6; affects 11 rows).
        const base = Math.max(0, -8.1324 * c1 + 1.4820);
        return m1 * Math.max(5e-4, Math.pow(base, 1.7784));
      }
    }),
    Object.freeze({
      id: "radice18",
      paperName: "Radice18",
      eqLabel: "Eq. (4)",
      category: "literature",
      complexity: 12,
      dependence: "Λ̃",
      predictors: Object.freeze(["lambda_tilde"]),
      formulaText: "max(10⁻³, 0.084 + 0.127 · tanh((Λ̃ − 567.1) / 405.14))",
      table1: Object.freeze({mse: 0.006179, mae: 0.057595, r2: 0.111014, bic: -524.063305, comp: 12}),
      fn: row => {
        const lam = requirePositive(row.lambda_tilde, "lambda_tilde");
        return Math.max(1e-3, 0.084 + 0.127 * Math.tanh((lam - 567.1) / 405.14));
      }
    })
  ]);

  const MODEL_MAP = Object.create(null);
  for (const model of MODELS) MODEL_MAP[model.id] = model;
  const MODEL_IDS = Object.freeze(MODELS.map(m => m.id));
  const SPLIT_IDS = Object.freeze(["all", "q1", "qlt1", "split-56-63", "split-48-71"]);
  const SPLIT_SET = new Set(SPLIT_IDS);

  function getModel(modelId) {
    if (typeof modelId !== "string" || !hasOwn(MODEL_MAP, modelId)) {
      throw new RangeError(`Unknown model "${String(modelId)}"`);
    }
    return MODEL_MAP[modelId];
  }

  function requireSplit(splitId) {
    if (typeof splitId !== "string" || !SPLIT_SET.has(splitId)) {
      throw new RangeError(`Unknown split "${String(splitId)}"`);
    }
    return splitId;
  }

  // Evaluate a model on a single BNS simulation row.
  // Precondition: star 1 is the lighter star (M1 <= M2, q = M1 / M2 <= 1);
  // enforced across all models whenever both M1 and M2 are provided.
  function predict(modelId, row, clamp = false) {
    const model = getModel(modelId);
    requireBoolean(clamp, "clamp");
    if (!row || typeof row !== "object") {
      throw new RangeError("Expected simulation row object");
    }
    validateMassOrdering(row);
    const raw = requireFiniteOutput(model.fn(row), model.id);
    return clamp ? Math.max(0, raw) : raw;
  }

  const FULL_PREDICTOR_FIELDS = Object.freeze(["M1", "M2", "C1", "lambda_tilde"]);

  function predictorKeyFor(row, fields) {
    return fields.map(field => row[field]).join("|");
  }

  function predictorKey(row) {
    return predictorKeyFor(row, FULL_PREDICTOR_FIELDS);
  }

  function findSharedPredictorOverlap(primary, secondary, modelId) {
    const primaryKeys = new Set(primary.map(predictorKey));
    const matchedRows = secondary.filter(row => primaryKeys.has(predictorKey(row)));
    const uniqueTuples = [...new Set(matchedRows.map(predictorKey))];
    const primaryC1 = new Set(primary.map(row => row.C1));
    const matchedC1Rows = secondary.filter(row => primaryC1.has(row.C1));
    const uniqueSharedC1 = [...new Set(matchedC1Rows.map(row => row.C1))];
    let modelSpecificOverlap = null;
    if (modelId !== undefined) {
      const model = getModel(modelId);
      const modelKey = row => predictorKeyFor(row, model.predictors);
      const primaryModelKeys = new Set(primary.map(modelKey));
      const matchedModelRows = secondary.filter(row => primaryModelKeys.has(modelKey(row)));
      const uniqueModelTuples = [...new Set(matchedModelRows.map(modelKey))];
      modelSpecificOverlap = Object.freeze({
        modelId: model.id,
        predictors: model.predictors,
        dependence: model.dependence,
        sharedRowCount: matchedModelRows.length,
        uniqueTupleCount: uniqueModelTuples.length,
        sharedIds: Object.freeze(matchedModelRows.map(r => r.id))
      });
    }
    return Object.freeze({
      sharedRowCount: matchedRows.length,
      uniqueTupleCount: uniqueTuples.length,
      sharedIds: Object.freeze(matchedRows.map(r => r.id)),
      sharedC1RowCount: matchedC1Rows.length,
      uniqueSharedC1Count: uniqueSharedC1.length,
      modelSpecificOverlap
    });
  }

  function subsetRows(splitId, modelId) {
    requireSplit(splitId);
    if (splitId === "all") return {kind: "single", rows: DATA};
    if (splitId === "q1") return {kind: "single", rows: DATA.filter(r => r.q === 1)};
    if (splitId === "qlt1") return {kind: "single", rows: DATA.filter(r => r.q < 1)};
    if (splitId === "split-56-63") {
      const primary = DATA.filter(r => r.group >= 1);
      const secondary = DATA.filter(r => r.group === 0);
      return {
        kind: "paired",
        primary,
        secondary,
        all: DATA,
        overlap: findSharedPredictorOverlap(primary, secondary, modelId)
      };
    }
    const primary = DATA.filter(r => r.group === 2);
    const secondary = DATA.filter(r => r.group < 2);
    return {
      kind: "paired",
      primary,
      secondary,
      all: DATA,
      overlap: findSharedPredictorOverlap(primary, secondary, modelId)
    };
  }

  function computeMetrics(rows, modelId, clamp = false) {
    if (!Array.isArray(rows) || rows.length === 0) {
      throw new RangeError("Expected non-empty simulation array");
    }
    const model = getModel(modelId);
    requireBoolean(clamp, "clamp");
    const n = rows.length;
    let sumY = 0;
    for (let i = 0; i < n; i++) {
      const row = rows[i];
      if (!row || typeof row !== "object") {
        throw new RangeError(`Expected simulation row object at index ${i}`);
      }
      sumY += requireNonNegative(row.M_disk, "M_disk");
    }
    const meanY = sumY / n;
    let sseY = 0;
    let hasVariance = false;
    const firstY = rows[0].M_disk;
    for (let i = 0; i < n; i++) {
      const y = rows[i].M_disk;
      if (y !== firstY) hasVariance = true;
      const dy = y - meanY;
      sseY += dy * dy;
    }
    const varY = sseY / n;

    let sse = 0;
    let sae = 0;
    let negCount = 0;
    let rawNegCount = 0;
    let minPred = Infinity;
    let maxPred = -Infinity;
    let rawMinPred = Infinity;
    let rawMaxPred = -Infinity;
    const points = new Array(n);
    const negativeRows = [];
    const activeNegativeRows = [];

    for (let i = 0; i < n; i++) {
      const row = rows[i];
      const canonicalQ = validateMassOrdering(row);
      const rawPred = requireFiniteOutput(model.fn(row), model.id);
      const pred = clamp ? Math.max(0, rawPred) : rawPred;
      const residual = requireFiniteOutput(pred - row.M_disk, `${model.id} residual`);
      sse += residual * residual;
      sae += Math.abs(residual);
      if (rawPred < 0) rawNegCount++;
      if (pred < 0) negCount++;
      if (rawPred < rawMinPred) rawMinPred = rawPred;
      if (rawPred > rawMaxPred) rawMaxPred = rawPred;
      if (pred < minPred) minPred = pred;
      if (pred > maxPred) maxPred = pred;
      const point = {
        index: row.index,
        id: row.id,
        q: canonicalQ,
        M1: row.M1,
        M2: row.M2,
        C1: row.C1,
        C2: row.C2,
        lambda_tilde: row.lambda_tilde,
        M_disk: row.M_disk,
        group: row.group,
        rawPred,
        pred,
        residual
      };
      points[i] = point;
      if (rawPred < 0) negativeRows.push(point);
      if (pred < 0) activeNegativeRows.push(point);
    }

    const mse = requireFiniteOutput(sse / n, `${model.id} MSE`);
    const mae = requireFiniteOutput(sae / n, `${model.id} MAE`);
    const rmse = Math.sqrt(mse);
    const rawR2 = hasVariance && varY > 0 ? 1 - mse / varY : null;
    const r2 = rawR2 !== null && Number.isFinite(rawR2) ? rawR2 : null;
    const rawBic = mse > 0 ? n * Math.log(mse) + model.complexity * Math.log(n) : null;
    const bic = rawBic !== null && Number.isFinite(rawBic) ? rawBic : null;

    return {
      modelId: model.id,
      complexity: model.complexity,
      clamp,
      n,
      meanY,
      varY,
      mse,
      mae,
      rmse,
      r2,
      bic,
      negCount,
      minPred,
      maxPred,
      rawNegCount,
      rawMinPred,
      rawMaxPred,
      points,
      negativeRows,
      activeNegativeRows
    };
  }

  function compactSummary(metrics) {
    return {
      n: metrics.n,
      meanY: metrics.meanY,
      varY: metrics.varY,
      mse: metrics.mse,
      mae: metrics.mae,
      rmse: metrics.rmse,
      r2: metrics.r2,
      bic: metrics.bic,
      negCount: metrics.negCount,
      minPred: metrics.minPred,
      maxPred: metrics.maxPred,
      rawNegCount: metrics.rawNegCount,
      rawMinPred: metrics.rawMinPred,
      rawMaxPred: metrics.rawMaxPred
    };
  }

  function evaluate(modelId, splitId = "all", clamp = false) {
    const model = getModel(modelId);
    requireSplit(splitId);
    requireBoolean(clamp, "clamp");
    const subset = subsetRows(splitId, modelId);
    if (subset.kind === "single") {
      const metrics = computeMetrics(subset.rows, modelId, clamp);
      const allModels = MODELS.map(m => {
        const res = m.id === modelId ? metrics : computeMetrics(subset.rows, m.id, clamp);
        return {model: m, metrics: compactSummary(res)};
      });
      return {
        kind: "single",
        model,
        split: splitId,
        clamp,
        metrics,
        allModels
      };
    }

    const metrics = computeMetrics(subset.all, modelId, clamp);
    const calibration = computeMetrics(subset.primary, modelId, clamp);
    const remaining = computeMetrics(subset.secondary, modelId, clamp);
    const mseRatio = calibration.mse > 0 ? remaining.mse / calibration.mse : null;
    const allModels = MODELS.map(m => {
      const allRes = m.id === modelId ? metrics : computeMetrics(subset.all, m.id, clamp);
      const calRes = m.id === modelId ? calibration : computeMetrics(subset.primary, m.id, clamp);
      const remRes = m.id === modelId ? remaining : computeMetrics(subset.secondary, m.id, clamp);
      return {
        model: m,
        metrics: compactSummary(allRes),
        calibration: compactSummary(calRes),
        remaining: compactSummary(remRes),
        mseRatio: calRes.mse > 0 ? remRes.mse / calRes.mse : null
      };
    });

    return {
      kind: "paired",
      model,
      split: splitId,
      clamp,
      metrics,
      calibration,
      remaining,
      mseRatio,
      overlap: subset.overlap,
      allModels
    };
  }

  const PROBE_MIN = 0.05;
  const PROBE_MAX = 0.5;

  const PROBE_LANDMARKS = Object.freeze({
    "low-c": 0.05,
    "zero-lo": EQ11_CUSP.cLeft,
    cusp: EQ11_CUSP.cMin,
    "zero-hi": EQ11_CUSP.cRight,
    buchdahl: 4 / 9,
    schwarzschild: 0.5
  });

  const PROBE_LANDMARK_ALIASES = Object.freeze({
    left: EQ11_CUSP.cLeft,
    right: EQ11_CUSP.cRight
  });

  // Single canonical binary64 landmark classifier shared by model and UI controller.
  // Uses exact IEEE-754 equality so adjacent float64 inputs retain their exact sign and URL.
  function matchProbeLandmark(c1) {
    if (typeof c1 !== "number" || !Number.isFinite(c1)) return null;
    if (c1 === EQ11_CUSP.cMin) return "cusp";
    if (c1 === EQ11_CUSP.cLeft) return "zero-lo";
    if (c1 === EQ11_CUSP.cRight) return "zero-hi";
    if (c1 === 4 / 9) return "buchdahl";
    if (c1 === 0.5) return "schwarzschild";
    if (c1 === 0.05) return "low-c";
    return null;
  }

  function probeCompactness(c1, clamp = false) {
    requirePositive(c1, "C1");
    requireBoolean(clamp, "clamp");
    const row = {C1: c1, M1: 1.4, M2: 1.4, lambda_tilde: 500};
    const eq11Raw = requireFiniteOutput(MODEL_MAP["eq-11"].fn(row), "eq-11");
    const eq11 = clamp ? Math.max(0, eq11Raw) : eq11Raw;
    const eq3Raw = requireFiniteOutput(MODEL_MAP["eq-3"].fn(row), "eq-3");
    const eq3 = clamp ? Math.max(0, eq3Raw) : eq3Raw;
    const lund25 = requireFiniteOutput(MODEL_MAP.lund25.fn(row), "lund25");
    const kruger20At14 = requireFiniteOutput(MODEL_MAP.kruger20.fn(row), "kruger20");

    const slopeMagAtC1 = requireFiniteOutput(0.1126 / (c1 * c1), "eq-11 slope");
    const landmark = matchProbeLandmark(c1);
    const atLeftZero = landmark === "zero-lo";
    const atCusp = landmark === "cusp";
    const atRightZero = landmark === "zero-hi";
    const inNegWindow = c1 > EQ11_CUSP.cLeft && c1 < EQ11_CUSP.cRight;

    const rawSlope = atCusp ? null : (c1 < EQ11_CUSP.cMin ? -slopeMagAtC1 : slopeMagAtC1);

    let activeSlope;
    let leftSlope;
    let rightSlope;
    if (!clamp) {
      activeSlope = rawSlope;
      if (atCusp) {
        leftSlope = -EQ11_CUSP.slopeMag;
        rightSlope = EQ11_CUSP.slopeMag;
      } else {
        leftSlope = rawSlope;
        rightSlope = rawSlope;
      }
    } else if (atLeftZero) {
      activeSlope = null;
      leftSlope = -0.1126 / (EQ11_CUSP.cLeft * EQ11_CUSP.cLeft);
      rightSlope = 0;
    } else if (inNegWindow) {
      activeSlope = 0;
      leftSlope = 0;
      rightSlope = 0;
    } else if (atRightZero) {
      activeSlope = null;
      leftSlope = 0;
      rightSlope = 0.1126 / (EQ11_CUSP.cRight * EQ11_CUSP.cRight);
    } else {
      activeSlope = rawSlope;
      leftSlope = rawSlope;
      rightSlope = rawSlope;
    }

    return {
      c1,
      clamp,
      eq11Raw,
      eq11,
      rawSlope,
      activeSlope,
      leftSlope,
      rightSlope,
      eq11Slope: activeSlope,
      eq11InNegWindow: inNegWindow,
      eq11PostKink: c1 > EQ11_CUSP.cMin,
      eq3Raw,
      eq3,
      lund25,
      kruger20At14
    };
  }

  function requireProbeCompactness(c1) {
    requirePositive(c1, "C1");
    if (c1 < PROBE_MIN || c1 > PROBE_MAX) {
      throw new RangeError(`Expected compactness C1 in [${PROBE_MIN}, ${PROBE_MAX}], received ${String(c1)}`);
    }
    return c1;
  }

  function formatProbeToken(c1) {
    requireProbeCompactness(c1);
    return matchProbeLandmark(c1) || String(c1);
  }

  function formatHash(modelId, splitId, clamp, probeC1) {
    getModel(modelId);
    requireSplit(splitId);
    requireBoolean(clamp, "clamp");
    const base = `#b1/${modelId}/${splitId}/${clamp ? "clamped" : "raw"}`;
    if (probeC1 === undefined) return base;
    return `${base}/${formatProbeToken(probeC1)}`;
  }

  function parseHash(hash) {
    const fallback = {model: "eq-11", split: "all", clamp: false, probeC1: EQ11_CUSP.cMin, valid: false};
    if (typeof hash !== "string") return fallback;
    const trimmed = hash.trim();
    const match = /^#?b1\/([a-z0-9+-]+)\/([a-z0-9-]+)\/(raw|clamped|0|1)(?:\/([^/\s]+))?$/.exec(trimmed);
    if (!match) return fallback;
    const [, model, split, clampToken, c1Token] = match;
    if (!hasOwn(MODEL_MAP, model) || !SPLIT_SET.has(split)) return fallback;
    let probeC1 = EQ11_CUSP.cMin;
    if (c1Token !== undefined) {
      if (hasOwn(PROBE_LANDMARKS, c1Token)) {
        probeC1 = PROBE_LANDMARKS[c1Token];
      } else if (hasOwn(PROBE_LANDMARK_ALIASES, c1Token)) {
        probeC1 = PROBE_LANDMARK_ALIASES[c1Token];
      } else if (/^(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(c1Token)) {
        const val = Number(c1Token);
        if (!Number.isFinite(val) || val < PROBE_MIN || val > PROBE_MAX) return fallback;
        probeC1 = val;
      } else {
        return fallback;
      }
    }
    return {
      model,
      split,
      clamp: clampToken === "clamped" || clampToken === "1",
      probeC1,
      valid: true
    };
  }

  function buildSnapshot(
    modelId,
    splitId = "all",
    clamp = false,
    probeC1 = EQ11_CUSP.cMin,
    experimentUrl = "",
    precomputedResult = null
  ) {
    const validModel = getModel(modelId);
    requireSplit(splitId);
    requireBoolean(clamp, "clamp");
    requireProbeCompactness(probeC1);
    const result = (
      precomputedResult &&
      precomputedResult.model &&
      precomputedResult.model.id === validModel.id &&
      precomputedResult.split === splitId &&
      precomputedResult.clamp === clamp
    ) ? precomputedResult : evaluate(modelId, splitId, clamp);
    const probe = probeCompactness(probeC1, clamp);
    const snapshot = {
      schema: "openscilang.bns-disk-cusp.v1",
      experiment: experimentUrl ? experimentUrl.split("#", 1)[0] + formatHash(modelId, splitId, clamp, probeC1) : "",
      paper: DATASET_META.paperUrl,
      dataset: DATASET_META,
      calibration_proxy_provenance: CALIBRATION_PROXY_PROVENANCE,
      selection: {
        model: modelId,
        split: splitId,
        clamp,
        probe_C1: probeC1
      },
      model: {
        id: result.model.id,
        paper_name: result.model.paperName,
        equation: result.model.eqLabel,
        category: result.model.category,
        complexity: result.model.complexity,
        dependence: result.model.dependence,
        predictors: result.model.predictors,
        formula: result.model.formulaText,
        table1_printed: result.model.table1,
        is_diagnostic: Boolean(result.model.isDiagnostic),
        disclosed_inner_clamp: Boolean(result.model.disclosedInnerClamp)
      },
      metrics: compactSummary(result.metrics),
      eq11_cusp: EQ11_CUSP,
      eq11_probe: probe,
      all_models: result.allModels.map(entry => {
        const base = {
          id: entry.model.id,
          paper_name: entry.model.paperName,
          complexity: entry.model.complexity,
          table1_printed: entry.model.table1,
          metrics: entry.metrics
        };
        if (result.kind === "paired") {
          base.calibration = entry.calibration;
          base.remaining = entry.remaining;
          base.mse_ratio = entry.mseRatio;
        }
        return base;
      }),
      negative_rows: result.metrics.negativeRows.map(pt => ({
        id: pt.id,
        q: pt.q,
        M1: pt.M1,
        M2: pt.M2,
        C1: pt.C1,
        C2: pt.C2,
        lambda_tilde: pt.lambda_tilde,
        M_disk: pt.M_disk,
        group: pt.group,
        raw_pred: pt.rawPred,
        pred: pt.pred,
        residual: pt.residual
      }))
    };
    if (result.kind === "paired") {
      snapshot.calibration = compactSummary(result.calibration);
      snapshot.remaining = compactSummary(result.remaining);
      snapshot.mse_ratio = result.mseRatio;
      snapshot.overlap = result.overlap;
    }
    return snapshot;
  }

  const api = Object.freeze({
    DATASET_META,
    CALIBRATION_PROXY_PROVENANCE,
    DATA,
    DATA_C1_MIN,
    DATA_C1_MAX,
    MODELS,
    MODEL_IDS,
    SPLIT_IDS,
    EQ11_CUSP,
    PROBE_MIN,
    PROBE_MAX,
    PROBE_LANDMARKS,
    predict,
    findSharedPredictorOverlap,
    subsetRows,
    computeMetrics,
    evaluate,
    matchProbeLandmark,
    probeCompactness,
    formatProbeToken,
    formatHash,
    parseHash,
    buildSnapshot
  });

  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (typeof window !== "undefined") window.BNSDisk = api;
})();
