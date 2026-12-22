// English reading aids for the published catalog. Original records stay in their own files.
window.featuredEN = {
  sources: {
    hooke: "London, 1678, pp. 1–4 (microfilm n2–n5). The anagram Ut tensio sic vis, three spring experiments and the Rule or Law of Nature.",
    kirchhoff: "Annalen der Physik und Chemie, vol. 64, no. 4, pp. 513–514 (PDF 17–18). See plate V, fig. 4 (PDF 19).",
    galileo: "Crew and de Salvio, Third Day, Naturally Accelerated Motion, Theorem II, Proposition II, Corollary I, around pp. 209–210. Search for odd numbers, then see Sagredo’s argument (Sagr.) and Fig. 49.",
    boyle: "London, 1662, part II, ch. V, pp. 58–68. Compression table on p. 60, rarefaction on p. 64. Column E predicts pressure under the inverse relation.",
    descartes: "Cousin, vol. V, Paris, 1824. La Dioptrique, discourse II, p. 25 on the AH/IG ratio and p. 23 on reflection. First-edition pagination unconfirmed.",
    coulomb: "Bachelier reprint, date uncertain. Original memoir in the 1785 volume (printed 1788), pp. 569–577. Readings on p. 573, total torsion on p. 574 and notes on pp. 574–576.",
    kepler: "Linz, book V, ch. III, item VIII, pp. 189–190 (n280–n281). Search for proportio temporum periodicorum sesquialtera mediarum distantiarum.",
    "newton-cooling": "Philosophical Transactions 22, pp. 824–829. See the end of p. 827 and the geometric progression for hot iron in steady wind on p. 828.",
    newton: "Motte translation, Axioms, or Laws of Motion, Corollary I. Parallelogram of forces.",
    ohm: "First Berlin edition, §24, TextGrid pp. 177–179. Search for ganze reduzirte Länge and compare the 1841 translation, p. 478.",
    memoir: "Scientific Memoirs, vol. II, p. 478. S = A/L and the definitions of A and L.",
    einstein: "1920 translation of the 1905 paper, §5, Addition-Theorem of Velocities. Collinear case.",
    resistors: "§10.2, Resistors in Series and Parallel. Series circuits share current and parallel branches share voltage. See Figs. 10.11 and 10.14.",
    ohmic: "§9.4, Ohm’s Law. Linearity and its limits for ohmic components."
  },
  tasks: {
    "hooke-source": {
      title: "Read Hooke’s law in the original",
      brief: "Locate Ut tensio sic vis and the three experiments on pp. 1–4. Trace Power, Tension and space. Distinguish force from extension, and describe the baseline, proportional limit and elastic limit. Give one linear example and one broken assumption."
    },
    "spring-compose": {
      title: "Connect two springs in series and parallel",
      brief: "Check N, m, N/m and m/N. Compare series resistors with spring compliance. State when force or extension is shared. Give a correct example and a failed series calculation that adds stiffnesses."
    },
    "parallel-model": {
      title: "When does the parallel resistance rule apply?",
      brief: "Specify the common voltage, units and representation. Address fractional ohms, a zero-resistance short and an input that exposes accidental use of the series rule."
    },
    "kirchhoff-source": {
      title: "Trace Kirchhoff’s circuit laws",
      brief: "Find the network propositions in the 1845 paper. Record sign conventions and symbols. Relate the loop law to Ohm’s linear tension and S = A/L. Test a bridge and a failure of steady-state or contact assumptions."
    },
    "galileo-attack": {
      title: "Break Galileo’s odd-number rule",
      brief: "Use exact rational inputs to break the 1:3:5:7 pattern. Distinguish initial velocity, unequal intervals and drag from integration defects. Report inputs, expected and observed outputs and reproduction steps."
    },
    "boyle-source": {
      title: "Recalculate Boyle’s air compression table",
      brief: "Trace columns A–E on pp. 60 and 64. Identify column E as a prediction. Recompute PV and separate rounding or misprints from leaks and temperature changes. List assumptions including fixed gas quantity and absolute pressure."
    },
    "snell-model": {
      title: "When does Snell’s law admit a refracted ray?",
      brief: "Use Descartes’ lengths to specify n₁h₁ = n₂h₂, units and domain. For n₁ > n₂ give an input above the critical angle, and distinguish this physical limit from numerical error."
    },
    "coulomb-source": {
      title: "Recheck Coulomb’s three torsion balance readings",
      brief: "Find the readings on pp. 573–574. Verify total torsion, recompute τd² and the power exponent. Check leakage, zero offset, arc versus chord and finite sphere size separately from rounding."
    },
    "kepler-model": {
      title: "Where does the period–distance law hold?",
      brief: "Find the sesquialtera claim in book V, ch. III. Specify years, AU, semimajor axis and fixed-point cross multiplication. Explain the common central body and negligible mass assumptions. Give a cross-system failure."
    },
    "cooling-attack": {
      title: "Test Newton’s geometric cooling rule",
      brief: "Distinguish geometric decay from a linear temperature drop with a minimal example. Check ambient subtraction and stability of the time step. Separate implementation bugs from model failure when radiation dominates."
    },
    "kernel-vacuity-attack": {
      title: "Could a faulty circuit pass the specification?",
      brief: "Review preconditions, postconditions, assumptions and widening in lib.rt, specs and proofs. Build a Python witness that passes a weak lemma yet returns the wrong voltage. Separate code, contract and physical failures. Cite a receipt for the exact version tested. Mark untested variants as pending."
    },
    "ohm-source": {
      title: "Recover the three symbols in Ohm’s original law",
      brief: "Compare the 1827 German text with the 1841 translation, p. 478. Record the meaning, page and modern analogue of S, A and L. Flag uncertain translations and distinguish a whole circuit from one component."
    },
    "series-model": {
      title: "When do two resistances add?",
      brief: "Specify the series assumptions for two ideal resistors, units in ohms and integer representation. Explain why zero resistance is allowed at fixed current. Give an input where current branches and the rule fails."
    },
    "voltage-model": {
      title: "From a whole circuit to one component",
      brief: "Explain the assumptions behind moving from S = A/L to V = IR. Separate algebra from physics. Address non-ohmic elements and integer approximation."
    },
    "series-proof": {
      title: "Can the sum of two resistances overflow?",
      brief: "Check the AnTT contract for series in a trusted, isolated environment. Test two 255 Ω inputs. Record pinned versions, full build logs, unresolved goals and axioms."
    },
    "circuit-compose": {
      title: "Compose resistance and voltage drop",
      brief: "Connect the output of series to the resistance input of voltage. Check amperes, ohms and volts. Compare adding first with adding the individual drops. List domains, upper bounds and proof obligations."
    },
    "voltage-attack": {
      title: "Find a plausible input that breaks the implementation",
      brief: "Give a minimal counterexample. Distinguish numeric overflow from a broken physical assumption. Include inputs, expected and actual results, and reproduction steps."
    },
    "circuit-proof": {
      title: "Independently review the composed AnTT contract",
      brief: "Check circuit against natural-number addition and multiplication. Review intermediate types, external assumptions and build flags. Supply reproducible evidence and preserve the original goal on failure."
    },
    "newton-source": {
      title: "Revisit Newton’s parallelogram of forces",
      brief: "Locate the construction in Corollary I. Distinguish forces from displacements over equal times. Give a perpendicular example and list the assumptions a formalization must keep."
    },
    "velocity-attack": {
      title: "When does adding velocities fail?",
      brief: "Extract the collinear, same-direction composition rule from §5. Use dimensionless rational numbers to distinguish classical addition from relativistic composition. State the reference frames, domain and denominator conditions."
    }
  },
  notes: {
    "ohm-source": {
      summary: "Ohm’s §24 describes the whole steady circuit. The 1841 translation gives S = A/L on p. 478. Computing one component’s voltage needs another assumption.",
      artifact: "S measures current. A denotes the signed sum of tensions around the circuit, analogous to total electromotive force. L is the entire reduced length, analogous to total resistance. If L is nonzero, A = S × L. Two series resistors of 2 Ω and 3 Ω driven by 10 V carry 2 A. A local ohmic law gives drops of 4 V and 6 V.",
      limitations: ["The text assumes steady conditions and prismatic conductors, ignoring surrounding air. Branches, transients and non-ohmic parts need separate models.", "Formula images were missing in the plain German text. The translation, page images and conversion to SI need independent review. The modern analogues are interpretations.", "The original equation is undefined at L = 0. A zero-ohm wire at fixed current is an extra modeling convention."]
    },
    "newton-source": {
      summary: "Forces M and N produce displacements AB and AC in the same time. The diagonal AD is the combined displacement.",
      artifact: "Start at rest in one inertial frame, apply impulses and coast for one second. Displacements of 3 m east and 4 m north give a squared length of 25 m². If the northward distance took two seconds, its one-second contribution is 2 m and the squared length becomes 13 m².",
      limitations: ["Rest, impulses and orthogonal axes are modern choices. Adding squared lengths directly requires perpendicular components.", "Force and displacement have different units. This note has no checked Rattle or AnTT proof."]
    },
    "voltage-attack": {
      summary: "An eight-bit sum can wrap before widening, erasing a voltage drop.",
      artifact: "At 1 A, series resistors of 1 Ω and 255 Ω produce 256 V. Summing modulo 256 first yields 0 V. Widen both inputs to u16 before adding.",
      limitations: ["This deliberately faulty implementation demonstrates wrapping. It establishes neither a Rattle flaw nor an AnTT proof of the kernel."]
    },
    "velocity-attack": {
      summary: "Two velocities of 3c/5 measured in successive frames give 6c/5 by addition and 15c/17 by Einstein’s §5. Clamping the sum to c also fails.",
      artifact: "For aligned inertial frames and motion along the positive axis, let a = v/c = p/q and b = w/c = r/s. Then U/c = (ps + rq)/(qs + pr). The denominator exceeds the numerator by (q − p)(s − r) > 0.",
      limitations: ["Both ratios lie in [0, 1) and refer to specified frames. Opposite or noncollinear motion is outside the model.", "Fixed-width arithmetic needs overflow checks. No checked formal proof or empirical validation is claimed."]
    }
  }
};
