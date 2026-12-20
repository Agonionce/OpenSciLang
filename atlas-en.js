"use strict";

// English presentation of tools/tracks.txt and tools/build_atlas.py. Keep the
// atlas snapshot, paper titles and identifiers in their original form.
(() => {
  const fieldEN = {
    数学物理: "Mathematical physics",
    流体力学: "Fluid mechanics",
    非线性系统: "Nonlinear systems",
    材料科学: "Materials science",
    凝聚态物理: "Condensed matter physics",
    能源科学: "Energy science",
    天体物理: "Astrophysics",
    地球与气候: "Earth and climate"
  };

  // Each topic supplies its name, research question and suggested check.
  const topics = {
    wave: ["Wave equation",
      "How can we separate wave propagation in the model from phase drift caused by the numerical grid?",
      "Hold the wave number fixed and compare phase shifts at two step sizes."],
    heat: ["Heat equation",
      "Can we account separately for the contributions of boundary flux and internal heat sources to total heat?",
      "With no internal sources, check total heat with and without an insulated boundary."],
    ns: ["Navier–Stokes equations",
      "Which conservation properties of the continuous equations are lost in the discrete solution?",
      "Distinguish viscous dissipation, work at the boundary and numerical dissipation."],
    schrodinger: ["Schrödinger equation",
      "When does the system preserve the norm, and which potentials or boundaries break that property?",
      "Compare the change in norm for a real potential and for a system with a dissipative term."],
    maxwell: ["Maxwell’s equations",
      "Does time evolution preserve the initial divergence constraints?",
      "Start with a source-free case and identify the conditions at material interfaces."],
    diffusion: ["Diffusion equation",
      "Can a scheme maintain the prescribed flux, conserve mass and keep the solution nonnegative?",
      "Start with a localized nonnegative pulse and check the minimum value after one step."],
    boltzmann: ["Lattice Boltzmann method",
      "When collision and streaming are separate steps, which step changes mass or momentum?",
      "Check the zeroth and first moments in one cell before and after collision."],
    oscillator: ["Oscillators",
      "In what limit does the relation between amplitude, frequency and damping reduce to a linear model?",
      "Compare the periods of free and weakly driven oscillations."],
    fracture: ["Fracture mechanics",
      "Do measurements of the same fracture property remain comparable across specimen sizes?",
      "Keep geometric ratios fixed and record crack length and specimen width."],
    turbulence: ["Turbulence",
      "Can we separate an observed scaling law from the effects of finite resolution?",
      "Vary the fitting interval and compare the exponents and their uncertainties."],
    convection: ["Natural convection",
      "How do geometry and boundary conditions affect the link between temperature difference and stronger flow?",
      "Compare dimensionless heat fluxes at the same Rayleigh number."],
    porous: ["Porous media",
      "What information is lost when averaging from pore scale to continuum scale?",
      "Hold porosity fixed and compare geometries with different connectivity."],
    elastic: ["Elastic moduli",
      "Can we reproduce the reported modulus over the same strain and load ranges?",
      "Compare tangent and secant moduli. Give their dimensions and the intervals used."],
    conductivity: ["Thermal conductivity",
      "How can we distinguish apparent thermal conductivity from contact resistance and finite-size effects?",
      "Fix the temperature difference and check the predicted heat flow when thickness doubles."],
    superconductivity: ["Superconductivity",
      "Do different criteria yield comparable scales for the superconducting transition?",
      "Distinguish onset, midpoint, zero-resistance and thermodynamic definitions."],
    graphene: ["Graphene",
      "Do layer count and substrate conditions affect how the observable should be normalized?",
      "Distinguish single from multiple layers and quantities per unit area from quantities per unit volume."],
    perovskite: ["Perovskite photovoltaics",
      "How much of the difference in device performance can measurement conditions explain?",
      "Check the active area, scan direction and steady-state power separately."],
    ferro: ["Ferroelectricity",
      "Does the present field determine polarization uniquely, or does the response depend on field history?",
      "Compare the rising and falling branches at the same field strength."],
    thermoelectric: ["Thermoelectric transport",
      "Do the transport coefficients being combined refer to the same temperature and direction?",
      "Check the units of electrical conductivity, thermal conductivity and the Seebeck coefficient."],
    phonon: ["Phonons",
      "At what scales can we reproduce the dependence of frequency or lifetime on wave vector?",
      "Distinguish angular frequency from ordinary frequency and check the long-wavelength limit."],
    blackhole: ["Black holes",
      "How does the choice of coordinates or units affect the interpretation of characteristic black hole scales?",
      "Check the conversion from geometric to physical units and track dimensionless quantities."],
    gravity: ["Gravitational waves",
      "When can different source parameters explain the same waveform features?",
      "Distinguish frequencies and times in the source and observer frames."],
    dark: ["Dark matter",
      "How sensitive are the inferences to the background model and the prior on normalization?",
      "Change one background assumption and distinguish upper limits from point estimates."],
    galaxy: ["Galaxy formation",
      "How can we separate evolutionary trends from selection effects across samples?",
      "Apply the same mass threshold to two redshift intervals."],
    exoplanet: ["Exoplanets",
      "Which assumptions about the host star or orbit affect the inferred planetary parameters?",
      "Vary one stellar parameter and track how its error propagates to the planetary parameters."],
    pulsar: ["Pulsars",
      "How do the time reference and observing window affect the detection of periodic signals?",
      "Check the units and signs of the period, frequency and their time derivatives."],
    lensing: ["Gravitational lensing",
      "Can different mass distributions produce the same lensing observables?",
      "Fix the source and lens distances. Identify a parameter degeneracy or a condition that breaks it."],
    solar: ["Solar wind",
      "Can we separate spatial structure from changes over time at the observation point?",
      "Specify the observing location, propagation delay and sampling interval."],
    sea: ["Sea level change",
      "Where do absolute and relative sea levels give different conclusions?",
      "Account explicitly for vertical land motion and check the reference year and rates."],
    glacier: ["Glaciers",
      "Are changes in area, thickness and mass consistent over the same time window?",
      "Distinguish ice thickness change, water equivalent and the area of integration."],
    moisture: ["Soil moisture",
      "How much of the bias between point measurements and remote estimates comes from sampling scale?",
      "Compare measurements at the same time, matching depth, footprint and volumetric water content."],
    rain: ["Precipitation",
      "Does aggregation over time hide changes in precipitation frequency or intensity?",
      "Compare events with equal totals but different durations."],
    evap: ["Evapotranspiration",
      "Can independent estimates from energy and water balances be compared?",
      "Identify the valid ranges of potential, reference and actual evapotranspiration."],
    aerosol: ["Aerosol optical depth",
      "Do instruments agree when wavelength and viewing geometry match?",
      "Record the wavelength and collocation window, then compare dimensionless optical depths."],
    quake: ["Ground motion",
      "Can observations distinguish site response from attenuation with distance?",
      "Hold magnitude fixed and check the distance definition and units of peak values."],
    ocean: ["Sea surface temperature",
      "Do anomalies persist across climate baselines and spatial aggregation methods?",
      "Use two reference periods for the same observation and distinguish absolute temperatures from anomalies."],
    turbine: ["Wind turbines",
      "In which operating regimes does the relation between wind, rotor speed and power output change?",
      "Check the regimes before and after reaching rated power and the windows used to average wind speed."],
    photovoltaic: ["Photovoltaic systems",
      "Which step in estimating energy production from irradiance is most sensitive to changes in input?",
      "Distinguish instantaneous power from integrated energy and check area and time step."],
    battery: ["Lithium-ion batteries",
      "How sensitive is the capacity estimate to operating conditions and the definition of a cycle?",
      "Match C-rate, temperature and reference capacity before comparing normalized results."],
    storage: ["Thermal energy storage",
      "Can we account for each difference between nominal stored heat and recoverable heat?",
      "Check mass and temperature difference and look for double counting of sensible and latent heat."],
    entropy: ["Entanglement entropy",
      "How do subsystem choice and finite size affect the scaling of entropy?",
      "Fix the partition and logarithm base and compare two system sizes."],
    chaos: ["Chaotic dynamics",
      "Do trajectories diverge because of the dynamics or because of integration error?",
      "Vary the step size and initial perturbation separately and compare finite-time growth rates."],
    bifurcation: ["Bifurcations",
      "Can we independently locate a change in stability as a parameter varies?",
      "Compare states on both sides of the critical value to distinguish a bifurcation from a transient."],
    fluid: ["Fluid dynamics",
      "How do the control volume and boundary conditions change the balance equations?",
      "Identify the contributions from inlets, outlets, walls and source terms."],
    shallow: ["Shallow water equations",
      "Can a discrete update preserve both a lake at rest and nonnegative water depth?",
      "Check still water over a flat bed and the wet–dry interface separately."],
    acoustic: ["Acoustic waves",
      "How do frequency, boundaries and material properties affect propagation or reflection?",
      "Compare incident, transmitted and reflected energy fluxes in a lossless case."],
    crystal: ["Photonic crystals",
      "Does rescaling the geometry preserve dimensionless spectral features?",
      "Distinguish vacuum wavelength, lattice constant and material dispersion."],
    magnetic: ["Magnetic anisotropy",
      "How do direction and the energy reference affect the inferred strength of anisotropy?",
      "Swap two directions and check the sign of the energy difference and the volume used for normalization."],
    cloud: ["Cloud radiation",
      "Does the sign of the radiative effect depend on altitude, spectral band and flux convention?",
      "State the positive direction for longwave, shortwave and net fluxes separately."],
    stellar: ["Stellar evolution",
      "Can observables at different evolutionary stages distinguish the effects of mass and age?",
      "Fix the initial composition and compare two hypotheses about mass or age."]
  };

  const cues = {
    追溯依据: ["Trace a claim to its source",
      "Trace a citation back to its original evidence. Compare the definitions and identify any assumptions lost in citation."],
    检验命题的前提: ["Test the assumptions",
      "Choose a decidable necessary condition. Write an AnTT proposition and a Rattle contract. Check that the assumptions admit an input and list remaining proof obligations."],
    重建解析特例: ["Reconstruct an analytic special case",
      "Choose an exactly representable case. State an AnTT equality and Rattle preconditions. Show the substitution into the original relation and list any missing lemmas."],
    核对耦合接口: ["Check coupled interfaces",
      "Divide one relation into two Rattle interfaces. Match intermediate variables, units and assumptions. Show one worked composition and one rejected input."],
    寻找失效边界: ["Find the failure boundary",
      "Vary one condition in a checkable prediction. Provide baseline and perturbed inputs, an error threshold and a failure criterion. Report the search domain even if you find no counterexample."],
    区分拟合和外推: ["Distinguish fitting from extrapolation",
      "Select a testable prediction and give an in-domain baseline and an out-of-domain input. Separate physical constraints, training range and evaluation metrics."],
    复核观测量: ["Check an observable",
      "Trace an observable from a figure or table. Recover the units, uncertainties and processing steps. Distinguish direct readings from model inferences."],
    检查跨尺度映射: ["Check a mapping across scales",
      "Map inputs to intermediate quantities and then to outputs. Supply composable Rattle function signatures and test rejection with a dimensionally inconsistent input."],
    还原计算步骤: ["Reconstruct a computation",
      "Draft a runnable Rattle function for one update or data processing rule. Specify precision, truncation and overflow handling. Check one output by hand."],
    分离混杂因素: ["Isolate a confounding factor",
      "Identify a main effect and a competing explanation. Design paired inputs that vary only one factor. Give a criterion and the evidence needed to distinguish the explanations."],
    提取最小模型: ["Extract a minimal model",
      "Select a quantitative relation. Define Rattle inputs, a return type and an AnTT postcondition. Provide a valid example with units and an input that should be rejected."]
  };

  const spotlight = {
    "10.3390/math8060874": {
      title: "Can a fractional derivative use a finite history?",
      question: "For a time derivative of order between 1 and 2, how does the error bound depend on the number of past steps retained?",
      brief: "Check the derivative definition and both initial conditions. Choose a time function you can evaluate by hand and compare full and truncated histories. Supply a discrete Rattle state, a rounding policy, an AnTT proposition about one-step error and a counterexample. Keep the numerical approximation distinct from an exact continuous solution."
    },
    "10.3390/math9080834": {
      title: "How sensitive is boundary feedback to misplaced heat sources?",
      question: "Which assumption behind the stability result fails first when several point sources shift position?",
      brief: "Locate the separate assumptions for state and output feedback. Hold other parameters fixed and supply input sets for the original and perturbed source locations. Distinguish loss of a proof guarantee from actual divergence of the numerical trajectory. Give a reproducible error measure."
    },
    "10.3390/app9142899": {
      title: "Can we test law discovery and candidate evaluation separately?",
      question: "If the electromagnetic field is represented differently, will the algorithm still select an equivalent Maxwell relation?",
      brief: "Reconstruct a candidate equation and its data constraints. Propose independent interfaces for generating and judging candidates. Describe a finite input check in Rattle. Construct an incorrect candidate that fits the sample almost as well and give an extra observation or boundary condition to distinguish it."
    }
  };

  function localizeAtlas({tracks, sources, tasks}) {
    const byTrack = new Map(tracks.map(track => [track.id, track]));
    const bySource = new Map(sources.map(source => [source.id, source]));
    for (const track of tracks) {
      if (!Object.hasOwn(topics, track.id) || track.originalTitle) continue;
      track.originalTitle = track.title;
      track.fieldLabel = fieldEN[track.field];
      [track.title, track.question, track.probe] = topics[track.id];
    }
    for (const source of sources) {
      source.locator = source.locator.replace("Crossref 许可标记 CC BY 4.0（出版版）", "Crossref license tag CC BY 4.0 (version of record)")
        .replace("Crossref 许可标记 CC BY 4.0（接受稿）", "Crossref license tag CC BY 4.0 (accepted manuscript)");
    }
    for (const task of tasks) {
      const source = bySource.get(task.source);
      const track = byTrack.get(task.track);
      if (!source || !track?.originalTitle) continue;
      const focus = task.brief.match(/ 对读线索（([a-z0-9 /]+)）：/i)?.[1];
      const special = spotlight[source.url.replace("https://doi.org/", "")];
      if (special && task.question) {
        if (task.title === special.title) continue;
        Object.assign(task, special);
      } else {
        // Use the assigned cue instead of reclassifying papers by title.
        const label = task.title.split(" · ").at(-1);
        if (!Object.hasOwn(cues, label)) continue;
        const [title, instruction] = cues[label];
        task.title = track.title + " · " + title;
        task.brief = "Check the relevant equation, figure, table or passage in “" + source.title +
          "” and cite its location. " + instruction + " " + track.probe +
          " If this check does not apply, identify the conflicting assumption in the paper and propose an alternative.";
      }
      if (focus) {
        task.brief += "\nCompare the papers’ variable definitions using the shared terms “" + focus +
          "”. State when one contract could cover both, or give evidence of an incompatibility.";
      }
    }
  }

  if (typeof module !== "undefined") module.exports = {fieldEN, localizeAtlas, topics, cues, spotlight};
  else Object.assign(window, {fieldEN, localizeAtlas});
})();
