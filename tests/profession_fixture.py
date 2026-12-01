"""Nachgebaute Wowhead-Fertigkeitsseite (Aufbau wie www.wowhead.com/forever/de/skill=197 am 30.11.2026, gekürzt).

Echt übernommen: die Schreibweise der Listen (mehrzeilig mit id: "recipes" in doppelten Anführungszeichen,
einzeilig mit id: '…'), die Felder der Zeilen (colors, creates, learnedat, reagents, source, trainingcost,
sourcemore) und WH.Gatherer.addData mit zuerst englischen Namen (aus Kommentaren), dann deutschen.
Händlerware (Faden, Farbstoff) hat wie bei Wowhead „buyprice“ in jsonequip, alles andere nur „sellprice“.
Rezepte: Rote Leinenrobe (Drop/Geangelt/Taschendiebstahl), Runenstoffgürtel (Lehrer), Dämonenherzgamaschen
(Händler), Flimmerkernwickeltücher (ohne Quelle), Schattenzwirnmaske (Quest), Mondstoffrobe (Rezept heißt wie
der Gegenstand, nicht wie der Zauber), Fraktionsbanner (ohne Farben und ohne Gegenstand).
"""

SKILL_197 = r'''<!DOCTYPE html><html><head><title>Schneiderei - Fertigkeit - WoW Forever</title></head><body>
<script>WH.Gatherer.addData(3, 16, {"2598":{"name_enus":"Pattern: Red Linen Robe","quality":2,"icon":"inv_scroll_06","jsonequip":{"reqskill":197,"reqskillrank":25}},"7994":{"name_enus":"Plans: Orcish War Leggings","quality":2,"icon":"inv_scroll_06"}});
WH.Gatherer.addData(6, 16, {"3908":{"name_enus":"Tailoring","icon":"trade_tailoring"}});
WH.Gatherer.addData(7, 16, {"12":{"name_dede":"Wald von Elwynn"}});</script>
<script>
var tabsRelated = new Tabs({parent: WH.ge('jkbfksdbl4'), trackable: "WoW Skill"});
new Listview({
    template: 'spell',
    id: "recipes",
    name: "Rezepte",
    tabs: tabsRelated,
    parent: 'lkljbjkb574',
    note: "<a href=\"\/forever\/de\/spells\/professions\/tailoring?filter=20;1;0\">Diese Ergebnisse filtern<\/a>",
    sort: ['-skill', 'name'],
    hiddenCols: ['slot'],
    visibleCols: ['source'],
    data: [{"cat":11,"colors":[300,320,335,350],"creates":[18263,1,1],"displayName":"Flimmerkernwickeltücher","id":22759,"learnedat":300,"level":0,"name":"Flimmerkernwickeltücher","nskillup":1,"quality":4,"reagents":[[14342,6],[17010,8],[7078,2],[12810,6],[14341,4]],"schools":1,"skill":[197],"envChange":{"status":"unchanged","labels":[],"lines":[]}},{"cat":11,"colors":[300,320,325,330],"creates":[273940,1,1],"displayName":"Dämonenherzgamaschen","id":1292977,"learnedat":300,"level":0,"name":"Dämonenherzgamaschen","nskillup":1,"quality":4,"reagents":[[274030,5],[14342,3],[14048,22],[14341,8]],"schools":1,"skill":[197],"source":[5],"envChange":{"status":"new","labels":[],"lines":[]}},{"cat":11,"colors":[230,250,265,280],"creates":[14139,1,1],"displayName":"Mondstoffrobe","id":18560,"learnedat":230,"level":0,"name":"Mondstoffrobe","nskillup":1,"quality":3,"reagents":[[14342,4],[14341,2]],"schools":1,"skill":[197],"source":[2,5],"envChange":{"status":"unchanged","labels":[],"lines":[]}},{"cat":11,"colors":[210,225,240,255],"creates":[13856,1,1],"displayName":"Runenstoffgürtel","id":18402,"learnedat":210,"level":0,"name":"Runenstoffgürtel","nskillup":1,"quality":2,"reagents":[[14048,3],[14341,1]],"schools":1,"skill":[197],"source":[6],"trainingcost":10000,"envChange":{"status":"unchanged","labels":[],"lines":[]}},{"cat":11,"colors":[190,205,220,235],"creates":[10025,1,1],"displayName":"Schattenzwirnmaske","id":12086,"learnedat":190,"level":0,"name":"Schattenzwirnmaske","nskillup":1,"quality":2,"reagents":[[4339,8],[10285,2]],"schools":1,"skill":[197],"source":[4],"envChange":{"status":"unchanged","labels":[],"lines":[]}},{"cat":11,"displayName":"Fraktionsbanner","id":1229504,"level":0,"name":"Fraktionsbanner","nskillup":1,"reagents":[[2996,2]],"schools":1,"skill":[197],"source":[4,6],"envChange":{"status":"unchanged","labels":[],"lines":[]}},{"cat":11,"colors":[25,50,67,85],"creates":[2572,1,1],"displayName":"Rote Leinenrobe","id":2389,"learnedat":25,"level":0,"name":"Rote Leinenrobe","nskillup":1,"quality":2,"reagents":[[2996,3],[2320,2],[2604,2]],"schools":1,"skill":[197],"source":[2,16,21],"envChange":{"status":"unchanged","labels":[],"lines":[]}}],
});
new Listview({template: 'item', id: 'recipe-items', name: WH.TERMS.recipeitems, tabs: tabsRelated, parent: 'lkljbjkb574', note: "", data: [{"classs":9,"displayName":"Muster: Rote Leinenrobe","flags2":24580,"id":2598,"level":10,"name":"Muster: Rote Leinenrobe","quality":2,"skill":25,"slot":0,"source":[2,16,21],"subclass":2,"envChange":{"status":"updated","labels":["requirements_changed"],"lines":["[Skill Tailoring (25) instead of Tailoring (40)]"],"notShown":[]}},{"classs":9,"displayName":"Muster: Dämonenherzgamaschen","flags2":8192,"id":274008,"level":1,"name":"Muster: Dämonenherzgamaschen","quality":4,"skill":300,"slot":0,"source":[5],"sourcemore":[{"n":"Aisarra Nightmeadow","t":1,"ti":264797,"z":616}],"subclass":2},{"classs":9,"displayName":"Muster: Schattenzwirnmaske","flags2":24580,"id":10728,"level":38,"name":"Muster: Schattenzwirnmaske","quality":2,"skill":190,"slot":0,"source":[4],"sourcemore":[{"c":-264,"c2":5,"n":"Der Untermarkt","t":5,"ti":3402}],"subclass":2},{"classs":9,"displayName":"Muster: Robe aus Mondstoff","flags2":24580,"id":14526,"level":46,"name":"Muster: Robe aus Mondstoff","quality":3,"skill":230,"slot":0,"source":[2,5],"sourcemore":[{"n":"Feldmesser der Schattenschmiede","t":1,"ti":4844,"z":3},{"n":"Qia","t":1,"ti":11189,"z":618}],"subclass":2}]});
new Listview({template: 'item', id: 'crafted-items', name: WH.TERMS.crafteditems_stc, tabs: tabsRelated, parent: 'lkljbjkb574', data: [{"classs":4,"displayName":"Rote Leinenrobe","id":2572,"level":10,"name":"Rote Leinenrobe","quality":2,"slot":20,"source":[1],"sourcemore":[{"c":11,"icon":"inv_chest_cloth_31","n":"Rote Leinenrobe","s":197,"t":6,"ti":2389}],"subclass":1,"envChange":{"status":"unchanged","labels":[],"lines":[]}},{"classs":4,"id":13856,"name":"Runenstoffgürtel","quality":2,"slot":6,"subclass":1},{"classs":4,"id":273940,"name":"Dämonenherzgamaschen","quality":4,"slot":7,"subclass":1},{"classs":4,"id":18263,"name":"Flimmerkernwickeltücher","quality":4,"slot":9,"subclass":1},{"classs":4,"id":14139,"name":"Robe aus Mondstoff","quality":3,"slot":20,"subclass":1},{"classs":4,"id":10025,"name":"Schattenzwirnmaske","quality":2,"slot":1,"subclass":1}]});
new Listview({template: 'npc', id: 'trainers', name: WH.TERMS.trainers, tabs: tabsRelated, parent: 'lkljbjkb574', data: [{"classification":0,"displayName":"Eldrin","displayNames":["Eldrin"],"id":1103,"location":[12],"maxlevel":22,"minlevel":22,"name":"Eldrin","names":["Eldrin"],"react":[1,null],"tag":"Schneidergeselle","type":7},{"classification":0,"displayName":"Daryl Stack","displayNames":["Daryl Stack"],"id":2399,"location":[267],"maxlevel":56,"minlevel":56,"name":"Daryl Stack","names":["Daryl Stack"],"react":[1,1],"tag":"Schneidermeister","type":7}]});
WH.Gatherer.addData(3, 16, {"2598":{"name_dede":"Muster: Rote Leinenrobe","quality":2,"icon":"inv_scroll_06","jsonequip":{"reqskill":197,"reqskillrank":25}},"2572":{"name_dede":"Rote Leinenrobe","quality":2,"icon":"inv_chest_cloth_31","jsonequip":{"avgbuyout":1362,"reqlevel":5,"sellprice":99}},"2996":{"name_dede":"Leinenstoffballen","quality":1,"icon":"inv_fabric_linen_02","jsonequip":{"avgbuyout":83,"sellprice":40}},"2320":{"name_dede":"Grober Faden","quality":1,"icon":"inv_fabric_linen_03","jsonequip":{"avgbuyout":139,"buyprice":10,"sellprice":2}},"2604":{"name_dede":"Roter Farbstoff","quality":1,"icon":"inv_drink_04","jsonequip":{"avgbuyout":1982,"buyprice":50,"sellprice":12}},"13856":{"name_dede":"Runenstoffgürtel","quality":2,"icon":"inv_belt_10","jsonequip":{"avgbuyout":13000,"reqlevel":46,"sellprice":5112}},"14048":{"name_dede":"Runenstoffballen","quality":1,"icon":"inv_fabric_mageweave_02"},"14341":{"name_dede":"Runenfaden","quality":1,"icon":"spell_shadow_antimagicshell","jsonequip":{"avgbuyout":9161,"buyprice":5000,"sellprice":1250}},"14342":{"name_dede":"Mondstoff","quality":1,"icon":"inv_fabric_moonrag_01","jsonequip":{"avgbuyout":199632,"sellprice":4000}},"273940":{"name_dede":"Dämonenherzgamaschen","quality":4,"icon":"inv_pants_cloth_14"},"274030":{"name_dede":"Formbare Essenz der Natur","quality":4,"icon":"ability_druid_cyclone"},"18263":{"name_dede":"Flimmerkernwickeltücher","quality":4,"icon":"inv_misc_bandage_12"},"17010":{"name_dede":"Feuerkern","quality":2,"icon":"inv_misc_gem_bloodstone_01"},"7078":{"name_dede":"Essenz des Feuers","quality":2,"icon":"spell_fire_volcano"},"12810":{"name_dede":"Verzaubertes Leder","quality":1,"icon":"inv_misc_leatherscrap_08"},"14139":{"name_dede":"Robe aus Mondstoff","quality":3,"icon":"inv_chest_cloth_41"},"10025":{"name_dede":"Schattenzwirnmaske","quality":2,"icon":"inv_helmet_31"},"4339":{"name_dede":"Magiestoffballen","quality":1,"icon":"inv_fabric_mageweave_02"},"10285":{"name_dede":"Schattenseide","quality":1,"icon":"inv_fabric_silk_02"},"274008":{"name_dede":"Muster: Dämonenherzgamaschen","quality":4,"icon":"inv_scroll_03"}});
WH.Gatherer.addData(6, 16, {"2389":{"name_dede":"Rote Leinenrobe","icon":"inv_chest_cloth_31"},"18402":{"name_dede":"Runenstoffgürtel","icon":"inv_belt_10"}});
</script>
</body></html>'''

# Seite des Rezepts „Runenstoffgürtel“ (Lehrer) und „Rote Leinenrobe“ (Rezeptgegenstand)
SPELL_18402 = r'''<html><head><title>Runenstoffgürtel - Zauber - WoW Forever</title></head><body><script>
new Listview({template: 'npc', id: 'taught-by-npc', name: WH.TERMS.taughtby, tabs: tabsRelated, parent: 'lkljbjkb574', data: [{"classification":0,"displayName":"Daryl Stack","displayNames":["Daryl Stack"],"id":2399,"location":[267],"maxlevel":56,"minlevel":56,"name":"Daryl Stack","names":["Daryl Stack"],"react":[1,1],"tag":"Schneidermeister","type":7}]});
new Listview({template: 'spell', id: 'recipes', name: WH.TERMS.recipes, tabs: tabsRelated, parent: 'lkljbjkb574', data: [{"cat":11,"colors":[210,225,240,255],"creates":[13856,1,1],"displayName":"Runenstoffgürtel","id":18402,"learnedat":210,"name":"Runenstoffgürtel","skill":[197]}]});
</script></body></html>'''

SPELL_2389 = r'''<html><head><title>Rote Leinenrobe - Zauber - WoW Forever</title></head><body><script>
new Listview({template: 'item', id: 'taught-by-item', name: WH.TERMS.taughtby, tabs: tabsRelated, parent: 'lkljbjkb574', data: [{"classs":9,"displayName":"Muster: Rote Leinenrobe","flags2":24580,"id":2598,"level":10,"name":"Muster: Rote Leinenrobe","quality":2,"skill":25,"slot":0,"source":[2,16,21],"subclass":2}]});
</script></body></html>'''

ITEM_2598 = r'''<html><head><title>Muster: Rote Leinenrobe - Gegenstand - WoW Forever</title></head><body><script>
new Listview({
    template: 'npc',
    id: 'dropped-by',
    name: WH.TERMS.droppedby,
    tabs: 'tabsRelated',
    parent: 'lkljbjkb574',
    computeDataFunc: Listview.funcBox.initLootTable,
        data: [{"classification":0,"displayName":"Waldspinne","displayNames":["Waldspinne"],"family":3,"id":30,"location":[12],"maxlevel":6,"minlevel":5,"name":"Waldspinne","type":1,"count":3,"outof":4122},{"classification":0,"displayName":"Defias-Halsabschneider","id":94,"location":[12],"maxlevel":8,"minlevel":7,"name":"Defias-Halsabschneider","type":7,"count":41,"outof":9120}],
});
new Listview({template: 'zone', id: 'fished-in', name: WH.TERMS.fishedin, tabs: 'tabsRelated', parent: 'lkljbjkb574', data: [{"category":0,"id":12,"maxlevel":10,"minlevel":1,"name":"Wald von Elwynn","territory":0,"count":4,"outof":12000}]});
new Listview({template: 'spell', id: 'teaches-recipe', name: WH.TERMS.teaches, tabs: 'tabsRelated', parent: 'lkljbjkb574', data: [{"cat":11,"colors":[25,50,67,85],"creates":[2572,1,1],"displayName":"Rote Leinenrobe","id":2389,"learnedat":25,"name":"Rote Leinenrobe","skill":[197]}]});
</script></body></html>'''


# Auctionator-Daten (wie load_auctionator sie liefert) für einen Realm: aktueller Preis m, Tagestief l je Tag
AUC_DAY = 2525                     # Auctionator-Tag (ab 1.1.2020) – 30.11.2026 ist Tag 2525
AUCTIONATOR = {
    "realms": {"Forever": {
        "2996": {"m": 95, "l": {str(AUC_DAY): 90}, "h": {str(AUC_DAY): 120}, "a": {str(AUC_DAY): 40}},
        "2320": {"m": 140, "l": {str(AUC_DAY): 130}, "h": {str(AUC_DAY): 150}, "a": {str(AUC_DAY): 10}},
        "2572": {"m": 1500, "l": {str(AUC_DAY): 1450}, "h": {str(AUC_DAY): 1700}, "a": {str(AUC_DAY): 3}},
        "14048": {"m": 3000, "l": {str(AUC_DAY): 2900}, "h": {str(AUC_DAY): 3300}, "a": {str(AUC_DAY): 80}},
        "13856": {"m": 15000, "l": {str(AUC_DAY): 14000}, "h": {str(AUC_DAY): 16000}, "a": {str(AUC_DAY): 2}},
        "14342": {"m": 180000, "l": {str(AUC_DAY): 175000}, "h": {str(AUC_DAY): 190000}, "a": {str(AUC_DAY): 5}},
    }, "Alter Realm": {
        "2996": {"m": 50, "l": {str(AUC_DAY - 40): 50}, "h": {str(AUC_DAY - 40): 60}, "a": {str(AUC_DAY - 40): 1}},
    }},
    "vendor": {}, "files": 1, "shared": {"Forever": {"14048": {"by": "Tom", "ts": 0, "current": True}}},
}
