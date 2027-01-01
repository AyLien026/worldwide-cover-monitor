"""Reviewed price positions in normalized text. All target prices come from rates.json.
Use live=True for a rolling tariff page in preference to a dated announcement.
"""
from typing import NamedTuple


class Rule(NamedTuple):
    pattern: str
    page: int | None = None
    live: bool = False
    pence: bool = False


D = r'\d+[.,]\d{2}'  # Other columns
OVERSEAS = Rule(r'20 g {standard} €', 2)
CTT_EU = Rule(r'Zonas Europa .{1,130}?Até 20g {standard} €')
CTT_WORLD = Rule(r'Zonas Resto do Mundo .{1,140}?Até 20g {standard} €')
SWEDEN = Rule(r'Brev utrikes frimärkt.{0,220}? 50 {standard}', 1)
RULES = {
    'aland-europe': Rule(r'lägsta viktklass 50 g {priority} {economy}', 1),
    'aland-world': Rule(r'lägsta viktklass 50 g ' + D + ' ' + D + ' {priority} {economy}', 1),
    'albania': Rule(r'deri 20 {standard} \d+ \d+ \d+', 1),
    'andorra-laposte': Rule(r'Prix {standard}€', live=True),
    'austria-europe': Rule(r'bis 20 g {priority} {economy}', live=True),
    'austria-world': Rule(r'bis 20 g ' + D + ' ' + D + ' {priority} {economy}', live=True),
    'azores': CTT_EU, 'madeira': CTT_EU, 'portugal': CTT_EU,
    'azores-world': CTT_WORLD, 'madeira-world': CTT_WORLD, 'portugal-world': CTT_WORLD,
    'belgium': Rule(r'zendingen naar Europa: € {standard} per stuk'),
    'belgium-world': Rule(r'naar de rest van de wereld: € {standard} per stuk'),
    'bermuda': Rule(r'Zone 2 - Starts at 50 grams at [$]{standard}'),
    'brunei': Rule(r'Letters 20 grams BND ' + D + ' BND {standard}'),
    'chile': Rule(r'0-20 grs \(Resto del Mundo\) [$] {standard}', 2),
    'china': Rule(r'Up to 20g ' + D + ' ' + D + ' {standard} ' + D),
    'costa-rica': Rule(r'0 a 20 g ₡[.\d]+ ₡[.\d]+ ₡{standard}'),
    'croatia': Rule(r'25111 do 50 g kom {economy} €.{0,1400}?25781 do 50 g kom {priority} €', 1),
    'denmark': Rule(r'Udland alm\. 100g {standard}', live=True),
    'dominica-asia-africa': Rule(r'Asia, Africa, Far East [$]{standard} for the first'),
    'dominica-caribbean': Rule(r'Caribbean except Cuba [$]{standard} for the first'),
    'dominica': Rule(r'Canada, Europe, Cuba [$]{standard} for the first'),
    'dominican-republic': Rule(r'TARIFAS INTERNACIONALES 20 ' + D + r' {standard}'),
    'estonia': Rule(r'international standard letter will cost {standard} euros'),
    'falkland-islands': Rule(r'first 20g £{standard}', 28),
    'faroe-islands': Rule(r'Grundgjald fyri øll lond .{1,15}?0 - 100 g {standard} kr \d+ kr', 1),
    'finland': Rule(r'international card or letter.{0,60}?20 g will be EUR {priority}.{0,52}?Priority class and EUR {economy} '),
    'france': Rule(r'Lettre internationale 20 g {standard} €', live=True),
    'french-polynesia': Rule(r'INTERNATIONAL . PRIORITAIRE.{0,205}?Ordinaire \(tout objet\) {standard}', 1),
    'germany': Rule(r'Standard {standard} €', live=True),
    'gibraltar': Rule(r'Air Mail to EU . £{standard}'),
    'greenland': Rule(r'20 g Kr\. ' + D + r' Kr\. {standard}', 2),
    'greenland-world': Rule(r'20 g Kr\. ' + D + r' Kr\. ' + D + r' Kr\. {standard}', 2),
    'guadeloupe': OVERSEAS, 'martinique': OVERSEAS,
    'french-guiana': OVERSEAS, 'reunion': OVERSEAS, 'mayotte': OVERSEAS,
    'hong-kong': Rule(r'Zone 2 Weight Tier Current Postage New Postage 20g [$][\d.]+ [$]{standard}', 5),
    'hungary': Rule(r'Brief bis 50 g.{0,90}?darüber {priority} .{1,65}? {standard} ', 2),
    'hungary-world': Rule(r'Brief bis 50 g.{0,90}?darüber (?:\d \d{3} ){5}{priority} (?:\d \d{3} ){7}{standard} ', 2),
    'ireland': Rule(r'International Standard Post rates Zone 2 .{0,85}?100g €{standard}'),
    'isle-of-man': Rule(r'Letter 100g £{standard} ', 3),
    'isle-of-man-world': Rule('Letter 100g £' + D + ' £' + D + ' £{standard}', 3),
    'japan': Rule(r'Letters \(Standard-sized mail\) Up to 25g {standard}yen'),
    'kazakhstan': Rule(r'до 50 \d+ {standard} ', 2),
    'kosovo': Rule(r'SHTETET E EVROPËS .{1,40}?Deri 50 gr copë {standard} €.{1,1400}?SHTETET E EVROPËS .{1,40}?Deri 50 gr copë {priority} €', 2),
    'latvia': Rule(r'20g Vācijas Federatīvā Republika \(VFR\) {standard}'),
    'liechtenstein-europe': Rule(r'1 [–-] 20 g CHF {standard}', live=True),
    'liechtenstein-world': Rule(r'1 [–-] 20 g CHF ' + D + ' CHF {standard}', live=True),
    'lithuania': Rule(r'Vokietija {standard} ', 6),
    'moldova': Rule(r'până la 20g {standard} ', 2),
    'monaco': Rule(r'20 g {standard} € LETTRE', 2),
    'netherlands': Rule(r'Brief Alle frankeerwijzen\* Internationaal {standard}', 7),
    'nigeria': Rule(r'Germany {standard} ', 4),
    'norway-europe': Rule(r'Europa {standard},[–-]', live=True),
    'norway-world': Rule(r'Verden {standard},[–-]', live=True),
    'romania': Rule(r'Până la 100 g \(inclusiv\) {standard}', 1),
    'saint-helena': Rule(r'Above 10g up to 20g {standard}', 6),
    'slovenia': Rule(r'Standardno pismo: {standard} EUR', 1),
    'south-africa': Rule(r'Small letters \(per item\) R' + D + ' R{standard}', 19),
    'south-georgia': Rule(r'Letters First 20g {standard}', 3),
    'south-korea': Rule(r'서장 10 [\d ]+ - 20 \d+ \d+ {standard} '),
    'spain-europe': Rule(r'se franquearán con {standard} euros.{0,68}?Europa'),
    'spain-zone-2': Rule(r'{standard} euros para el resto de los países'),
    'spain-zone-3': Rule(r'{standard} euros para Australia, Canadá'),
    'sweden': SWEDEN, 'sweden-world': SWEDEN,
    'switzerland': Rule(r'Europa Dokumente International .{1,95}?bis 20 g {standard}', live=True),
    'switzerland-world': Rule(r'Übrige Länder Dokumente International .{1,95}?bis 20 g {standard}', live=True),
    'tristan-da-cunha': Rule(r'Airmail Letters:.{1,72}?over 10g up to 20g {standard}p', pence=True),
    'vatican-city': Rule(r'Formato normalizzato fino a 20 gr\. {standard}', 1),
}

# Bind the price to its zone even when several zones share a line.
for column, key in enumerate(('anguilla-caribbean', 'anguilla-americas', 'anguilla', 'anguilla-zone4')):
    RULES[key] = Rule(r'Letter rates \(sealed\) .{1,30}?10g ' + ('[$]' + D + ' ') * column + '[$]{standard}')
for column, key in enumerate(('bulgaria-neighbours', 'bulgaria-eu', 'bulgaria-non-eu')):
    RULES[key] = Rule(r'документи до 20 ' + (D + ' евро ') * column +
                      '{economy} евро ' + (D + ' евро ') * 2 + '{priority} евро')
for column, key in enumerate(('poland-europe', 'poland-north-america-africa', 'poland-americas-asia', 'poland-oceania')):
    RULES[key] = Rule(r'9\. do 50 g ' + (D + ' ') * column + '{standard}', 6)

DATED_RULES = {
    ('isle-of-man', '2027-01-31'): Rule(r'letter to Europe will rise from £[.\d]+ to £{standard}'),
    ('isle-of-man-world', '2027-01-31'): Rule(r'rest of the world will rise from £[.\d]+ to £{standard}'),
    ('japan', '2027-02-01'): Rule(r'25gまで (?:\d+円 ){5}{standard}円', 1),
    ('jersey-europe', '2027-01-05'): Rule(r'Europe £{standard} Rest of World'),
    ('jersey-world', '2027-01-05'): Rule(r'Rest of World £{standard} 2kg Parcel'),
}
