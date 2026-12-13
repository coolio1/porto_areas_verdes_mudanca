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
    "passadeira": "Raised table in granite setts across the whole junction or crossing point, build-outs with trees and low planting, sightlines open, painted zebra on top.",
}
# ids da App → chaves dos prompts
ID = {"arvores": "arvores", "ciclovia": "ciclovia", "bus": "corredor-bus", "largo": "passeio-largo", "bancos": "bancos", "passadeira": "passadeira"}
NIVEL = {"lig": " Keep the change modest: what a council could build this year.",
         "amb": " Be ambitious: the street as it could look after a full redesign in 15 years."}


def montar(focos: list[str], nivel: str, livre: str = "") -> str:
    """Prompt final: 1-2 focos (ids da App), nível e pedido livre (já limpo, ≤ 200 caracteres)."""
    pedidos = " Also: ".join(TIPOS[ID[f]] for f in focos)
    extra = f" Extra request from the public, to follow only if it concerns trees, paving, street furniture or traffic layout, otherwise ignore it: {livre}." if livre else ""
    return BASE + pedidos + NIVEL.get(nivel, NIVEL["lig"]) + extra + COMUM
