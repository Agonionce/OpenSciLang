"""Fetch public bibliographic metadata into a local cache. No article text."""
import json, sys, time, urllib.request, urllib.parse, pathlib, datetime

folder = pathlib.Path(sys.argv[1])
folder.mkdir(exist_ok=True, parents=True)
terms = dict(pair.split('|') for pair in """wave|wave equation
heat|heat equation
ns|Navier Stokes equations
schrodinger|Schrodinger equation
maxwell|Maxwell equations
diffusion|diffusion equation
boltzmann|lattice Boltzmann
oscillator|oscillator
fracture|fracture mechanics
turbulence|turbulence
convection|natural convection
porous|porous media
elastic|elastic modulus
conductivity|thermal conductivity
superconductivity|superconductivity
graphene|graphene
perovskite|perovskite solar cells
ferro|ferroelectric
thermoelectric|thermoelectric
phonon|phonon
blackhole|black hole
gravity|gravitational waves
dark|dark matter
galaxy|galaxy formation
exoplanet|exoplanets
pulsar|pulsar
lensing|gravitational lensing
solar|solar wind
sea|sea level rise
glacier|glacier
moisture|soil moisture
rain|precipitation
evap|evapotranspiration
aerosol|aerosol optical depth
quake|ground motion
ocean|sea surface temperature
turbine|wind turbine
photovoltaic|photovoltaic
battery|lithium ion battery
storage|thermal energy storage
entropy|entanglement entropy
chaos|chaotic systems
bifurcation|bifurcation
fluid|fluid dynamics
shallow|shallow water equations
acoustic|acoustic waves
crystal|photonic crystal
magnetic|magnetic anisotropy
cloud|cloud radiative
stellar|stellar evolution""".splitlines())
for name, phrase in terms.items():
    dest = folder / (name+'.json')
    if dest.exists():
        continue
    url = 'https://api.crossref.org/works?' + urllib.parse.urlencode({
        'query.title': phrase,
        'rows': 850,
        'filter': 'type:journal-article,license.url:https://creativecommons.org/licenses/by/4.0/',
        'select': 'DOI,title,issued,container-title,license,update-to'
    })
    for attempt in range(3):
        try:
            req=urllib.request.Request(url,headers={'User-Agent':'OpenSciLang/1.0 (https://github.com/Ephemeral6/OpenSciLang)'})
            with urllib.request.urlopen(req, timeout=34) as f:
                entries=json.load(f)['message']['items']
            if not entries: raise ValueError('empty response')
            dest.write_text(json.dumps(dict(query=url,date=datetime.date.today().isoformat(),items=entries)),encoding='utf-8')
            print(name, len(entries),flush=True)
            break
        except Exception as exc:
            print(name,str(exc),flush=True)
            if getattr(exc,'code',None)==400:
                print(exc.read(500))
                raise
            time.sleep(12*(attempt+1))
    time.sleep(1.1)
