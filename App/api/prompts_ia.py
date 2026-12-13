"""Prompts do redesenho por tipo (fonte única; `_teste_ia/prompts_tipos.py` importa daqui).
V3 = vencedora do teste cego de 2026-12-08 (5 fotos; amostra pequena)."""
BASE = ("Edit this real street photo. Keep the buildings, camera angle, lighting, weather, perspective, road layout and every existing element and person exactly as they are; "
        "keep every existing person and vehicle; change only what is asked, at realistic human scale. Request: ")
COMUM = (" Photorealistic, same weather as the original, no new buildings, nothing that hides existing doors or shop fronts. "
         "New trees only under open sky, never under roofs, canopies or balconies; shadows only from visible objects. "
         "Do not add new people except those explicitly requested; never remove existing people. "
         "Parked cars may be removed only where the change requires it. "
         "No logos, no brand liveries; the only allowed text is the road word BUS. "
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
      "luzes": "luzes-pedonais"}
NIVEL = {"lig": " Keep the change modest: what a council could build this year.",
         "amb": " Be ambitious: the street as it could look after a full redesign in 15 years."}


def montar(focos: list[str], nivel: str, livre: str = "") -> str:
    """Prompt final: 1-2 focos (ids da App), nível e pedido livre (já limpo, ≤ 200 caracteres)."""
    pedidos = " Also: ".join(TIPOS[ID[f]] for f in focos)
    extra = f" Extra request from the public, to follow only if it concerns trees, paving, street furniture or traffic layout, otherwise ignore it: {livre}." if livre else ""
    return BASE + pedidos + NIVEL.get(nivel, NIVEL["lig"]) + extra + COMUM
