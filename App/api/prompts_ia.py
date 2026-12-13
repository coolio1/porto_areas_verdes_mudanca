"""Prompts do redesenho por tipo (fonte única; `_teste_ia/prompts_tipos.py` importa daqui).
V3 = vencedora do teste cego de 2026-12-08 (5 fotos; amostra pequena)."""
BASE = ("Edit this real street photo. Keep the buildings, camera angle, lighting, weather, perspective, road layout and every existing element and person exactly as they are; "
        "keep every existing person and vehicle; change only what is asked, at realistic human scale. Request: ")
COMUM = (" Photorealistic, same weather as the original, no new buildings, nothing that hides existing doors or shop fronts. "
         "New trees only under open sky, never under roofs, canopies or balconies; shadows only from visible objects. "
         "Do not add new people except those explicitly requested; never remove existing people. "
         "Parked cars may be removed only where the change requires it. "
         "No logos, no brand liveries and no text or letters anywhere, except the road word BUS when the request explicitly asks for a bus lane. "
         "Make the change clearly visible and bold, as a finished, well-designed street, not a timid tweak.")
TIPOS = {
    "arvores": "Plant a row of large mature street trees (12-15 m, trunks 40 cm, full green crowns reaching above the second-floor windows), one every 8-10 m along the nearest kerb, in flush tree pits with grilles, replacing the parked cars on that side. Show them in full leaf even if the photo is in autumn or winter. The trees are the dominant new element. No hedges, shrubs or ground planting strips.",
    "ciclovia": "Convert the nearest parking or traffic lane into a 2.5 m two-way cycle track raised to footway level, separated by a planted kerb with young trees, with white bicycle symbols; add one or two cyclists.",
    "corredor-bus": "Paint the nearest lane red-brown with one large BUS marking (exactly B-U-S, once) and a bus-lane sign, plus a boarding island stop with glass shelter and bench and one generic white city bus, no logos. The bus lane is reserved: no cars, vans or other vehicles in it, only the bus; private cars only in the remaining lanes.",
    "passeio-largo": "Rebuild a 4-5 m granite footway in place of parking, with a single strip for lamps and signs, trees and benches; wide enough for two prams; do not add people. Do not add any bus, bus lane, tram, rail, road markings or vehicle; if the space is a market, square or already pedestrian, only improve paving, trees and benches there.",
    "bancos": "Replace 2-3 parking spaces (or use the widest footway part) with a small pocket plaza: timber deck, benches facing each other, one tree under open sky, planters; keep a 2 m clear path.",
    "menos-sinais": "Declutter the footway: remove redundant traffic signs, extra poles, bollards and tangled street furniture, leaving a single combined pole for lamp and essential signs per stretch, so the footway is clear and tidy. Keep the paving, the road and all buildings unchanged. Do not add or paint any road marking or text, and no bus lane.",
    "sem-carros": "Remove every car parked on the footway or half on the kerb and make the footway free for walking; add low granite bollards or planters along the kerb so cars cannot park there again. Keep moving traffic and cars properly parked in the road. Do not add or paint any road marking or text, and no bus lane.",
    "esplanada": "Turn part of the nearest parking or kerb space into a lively cafe terrace: 3-4 small tables with chairs, parasols without any text or logo, planters, on a timber deck at footway level, keeping a 2 m clear walking path. Add a few seated customers. Do not add or paint any road marking or text, and no bus lane.",
    "jardim-chuva": "Replace the nearest strip of parking or paving with a planted rain garden: a shallow swale of native grasses and shrubs with granite edging, and next to it a small stone drinking fountain; keep a 2 m clear walking path. Do not add or paint any road marking or text, and no bus lane.",
    "pergola-sombra": "Build a timber or steel pergola with climbing vines over the nearest footway, 3 m high, leaving the shopfronts and doors fully visible beneath. Do not add or paint any road marking or text, and no bus lane.",
    "alcorques-vivos": "Fill every empty tree pit on the nearest footway with a healthy young tree and low flowering groundcover, keeping the granite kerb edging. Do not add or paint any road marking or text, and no bus lane.",
    "pilaretes": "Add a line of low granite bollards every 1.5 m along the kerb edge of the footway so no car can park on it, remove any car parked on the footway. Do not add or paint any road marking or text, and no bus lane.",
    "rebaixamento": "Lower the footway kerb at the crossing into a gentle flush ramp with yellow tactile paving, flat and wide enough for a wheelchair. Do not add or paint any road marking or text, and no bus lane.",
    "bicicletas-estac": "Replace one parking space with a row of 8 steel bicycle racks with parked bicycles, set on granite paving. Do not add or paint any road marking or text, and no bus lane.",
    "abrigo-paragem": "Add a glass bus shelter with a roof, bench and leaning rail at the existing stop, without any signs, text or advertising. Do not add or paint any road marking or text, and no bus lane.",
    "velas-sombra": "Hang two large triangular fabric shade sails in neutral sand colour above the square or widest footway, anchored to tall slim poles, buildings untouched. Do not add or paint any road marking or text, and no bus lane.",
    "vasos-floreiras": "Place large terracotta and granite planters with shrubs and flowers along the footway edge, spaced 3 m apart, leaving a 2 m clear path. Do not add or paint any road marking or text, and no bus lane.",
    "trepadeiras": "Plant climbing jasmine and wisteria rising from small pits at the base of the facades, covering the lower two floors partly, leaving windows and doors clear. Do not add or paint any road marking or text, and no bus lane.",
    "pavimento-granito": "Replace the asphalt patches and broken surface with neatly laid granite setts and flush granite kerbs, no potholes. Do not add or paint any road marking or text, and no bus lane.",
    "luzes-pedonais": "Add slim warm-white lamp posts at human height, 4-5 m, every 15 m along the footway, in dark metal, lamps off in daylight. Do not add or paint any road marking or text, and no bus lane.",
    "ilha-refugio": "Insert a planted pedestrian refuge island in the middle of the road at the existing crossing, with a low kerb and a tree. No text or letters anywhere and no bus lane.",
    "redutor-vel": "Add three flat-top speed cushions in granite across the road with yellow edge paint, evenly spaced. No text or letters anywhere and no bus lane.",
    "portal-zona30": "Narrow the road entrance with planted build-outs on both sides and a raised granite threshold, one lane in each direction. No text or letters anywhere and no bus lane.",
    "rua-pedonal": "Remove all cars and turn the street into a pedestrian granite promenade with trees in planters and benches, keep the existing people only. No text or letters anywhere and no bus lane.",
    "rua-escolar": "In front of the school gate, close the road to cars, extend the footway with a wide granite forecourt, bollards at the street ends, benches and trees, no text on the ground. No text or letters anywhere and no bus lane.",
    "recreio-chao": "Paint colourful hopscotch, a small racing track and geometric shapes on the pavement, flat painted shapes only, no letters or numbers. No text or letters anywhere and no bus lane.",
    "mesas-jogo": "Place two stone chess and draughts tables with stools on the widest footway, with a tree above. No text or letters anywhere and no bus lane.",
    "fachada-verde": "Cover the blank side wall with a green wall of ferns and climbers in a regular grid, up to the roofline, windows untouched. No text or letters anywhere and no bus lane.",
    "piso-permeavel": "Replace the paving with granite setts with wide grass-filled joints and a few planted strips, remove the asphalt. No text or letters anywhere and no bus lane.",
    "corrimao-declive": "Add a continuous steel handrail along the steep footway and a small resting bench every 20 m, existing steps kept. No text or letters anywhere and no bus lane.",
    "escada-rampa": "Add a gentle granite ramp with a handrail beside the existing steps, matching the existing stone. No text or letters anywhere and no bus lane.",
    "nebulizador": "Install a slim steel arch with a fine water mist spraying over the footway, with small puddles and wet paving, no text. No text or letters anywhere and no bus lane.",
    "paragem-eletrico": "Build a granite tram stop platform with a slim canopy beside the existing tracks, no text, no vehicles added. No text or letters anywhere and no bus lane.",
    "via-relvada": "Replace the asphalt between the existing tram tracks with short green grass, rails unchanged. No text or letters anywhere and no bus lane.",
    "ribeira-aberta": "Open the culverted stream as a shallow stone-lined channel with native planting along the street edge, with a footbridge. No text or letters anywhere and no bus lane.",
    "mercado-rua": "Place six simple market stalls with canvas awnings in plain colours along the street, with crates of produce, no signs, no new people. No text or letters anywhere and no bus lane.",
    "arcada-cobertura": "Add a continuous slim steel and glass canopy along the facades over the footway, keeping the shop fronts visible. No text or letters anywhere and no bus lane.",
    "cordas-luzes": "String warm festoon lights between buildings above the street at 5 m, lit, evening mood kept. No text or letters anywhere and no bus lane.",
    "pintura-chao": "Paint a large abstract geometric mural in bold colours across the road surface, with no letters or numbers. No text or letters anywhere and no bus lane.",
    "passadeira": "Raised table in granite setts across the whole junction or crossing point, build-outs with trees and low planting, sightlines open, painted zebra on top.",
}
# ids da App → chaves dos prompts
ID = {"arvores": "arvores", "ciclovia": "ciclovia", "bus": "corredor-bus", "largo": "passeio-largo", "bancos": "bancos", "passadeira": "passadeira",
      "sinais": "menos-sinais", "carros": "sem-carros", "esplanada": "esplanada", "chuva": "jardim-chuva",
      "pergola": "pergola-sombra",
      "alcorques": "alcorques-vivos",
      "pilaretes": "pilaretes",
      "rebaixamento": "rebaixamento",
      "bicicletas": "bicicletas-estac",
      "abrigo": "abrigo-paragem",
      "velas": "velas-sombra",
      "floreiras": "vasos-floreiras",
      "trepadeiras": "trepadeiras",
      "granito": "pavimento-granito",
      "luzes": "luzes-pedonais",
      "ilha": "ilha-refugio",
      "almofadas": "redutor-vel",
      "zonacalma": "portal-zona30",
      "pedonal": "rua-pedonal",
      "escolar": "rua-escolar",
      "recreio": "recreio-chao",
      "mesasjogo": "mesas-jogo",
      "empena": "fachada-verde",
      "permeavel": "piso-permeavel",
      "corrimao": "corrimao-declive",
      "escadarampa": "escada-rampa",
      "nebulizador": "nebulizador",
      "eletrico": "paragem-eletrico",
      "viarelvada": "via-relvada",
      "ribeira": "ribeira-aberta",
      "mercado": "mercado-rua",
      "arcada": "arcada-cobertura",
      "luzesuspensas": "cordas-luzes",
      "mural": "pintura-chao"}
NIVEL = {"lig": " Keep the change modest: what a council could build this year.",
         "amb": " Be ambitious: the street as it could look after a full redesign in 15 years."}


def montar(focos: list[str], nivel: str, livre: str = "") -> str:
    """Prompt final: 1-2 focos (ids da App), nível e pedido livre (já limpo, ≤ 200 caracteres)."""
    pedidos = " Also: ".join(TIPOS[ID[f]] for f in focos)
    extra = f" Extra request from the public, to follow only if it concerns trees, paving, street furniture or traffic layout, otherwise ignore it: {livre}." if livre else ""
    return BASE + pedidos + NIVEL.get(nivel, NIVEL["lig"]) + extra + COMUM
