"""Unit-aware reference regressions: bundles, similarly named items and net restrictions."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from turntables import inventory as I
assert len([w for w in I.WEAPONS.values() if not w.get('opt') and not w.get('book')])==37 and len([a for a in I.ARMOR.values() if not a.get('book')])==13 and len([g for g in I.GEAR.values() if not g.get('opt') and not g.get('book') and not g['id'].startswith(('food-','stuff-'))])==221
assert {g['id']:(g['cost'],g['weight'],g['kind']) for g in I.GEAR.values() if g['id'].startswith('stuff-')}=={'stuff-alchemy':('1 зм',.02,'gear'),'stuff-wood':('2 см за 12',.05,'gear'),'stuff-cloth':('2 см',4,'gear')}      # сырьё для работ на привале (turntables/tool_works.py)
assert len([g for g in I.GEAR.values() if g['id'].startswith('food-') and g.get('food')])==38      # еда — свой список сайта (turntables/food_rules.py)
# наборы: у каждого — состав из вещей справочника, и вместе они весят ровно столько, сколько набор
packs=[g for g in I.GEAR.values() if g['id'].startswith('pack-')]
assert len(packs)==7 and all(g.get('contents') for g in packs)
for g in packs:
    assert all(i in I.GEAR and q>=1 for i,q in g['contents']), g['id']
    assert abs(sum(I.GEAR[i]['weight']*q for i,q in g['contents'])-g['weight'])<0.01, g['id']
assert ['vestments',1] in I.GEAR['pack-priest']['contents'] and ['incense',2] in I.GEAR['pack-priest']['contents']
assert I.GEAR['alms-box']['name']=='Коробка для пожертвований' and 'cost' not in I.GEAR['censer']
assert I.GEAR['acid-vial']['cost']=='25 зм' and I.GEAR['acid-vial']['weight']==1
assert I.GEAR['pan-flute']['cost']=='12 зм' and I.GEAR['pan-flute']['weight']==2
assert I.GEAR['flute']['cost']=='2 зм' and I.GEAR['flute']['weight']==1
assert I.GEAR['arrows']['weight']*20==1
assert I.GEAR['bolts']['weight']*20==1.5
assert I.GEAR['blowgun-needles']['weight']*50==1
assert I.WEAPONS['net']['damage']==''
assert 'только одну атаку' in I.WEAPONS['net']['desc']
assert 'Сл 10' in I.WEAPONS['net']['desc']
assert 'Рюкзак, спальник' in I.GEAR['pack-explorer']['desc']
assert I.GEAR['pack-explorer']['weight']==59
# магические предметы SRD: зелья и масла, свитки заклинаний по кругам, палочки с зарядами
magic=[g for g in I.GEAR.values() if g.get('rarity')]
assert len(magic)==66 and all(g.get('magic') and g.get('desc') and g.get('en') and g.get('effect') for g in magic)
assert all(len(g['desc'])<=1000 for g in magic if not g['id'].startswith('staff-'))
assert all(g['kind']=='magic' and g['charges'] in (3,7) and g['recharge'] and g.get('charge_risk', True) for g in magic if g['id'].startswith('wand-'))
staffs=[g for g in magic if g['id'].startswith('staff-')]
assert len(staffs)==12 and sum(1 for g in staffs if g.get('charges'))==10 and I.GEAR['staff-of-healing']['recharge']=='1к6+4'
assert I.GEAR['staff-of-the-magi']['charges']==50 and 'charge_risk' not in I.GEAR['staff-of-the-magi']
assert [I.GEAR[f'spell-scroll-{n}']['name'] for n in (0,3,9)]==['Свиток заклинания (заговор)','Свиток заклинания (3 круг)','Свиток заклинания (9 круг)']
assert all(f'Свиток заклинания ({n} круг)' in {g['name'] for g in I.GEAR.values()} for n in range(1,10))  # как у клада и лавки
assert 'Сл 19' in I.GEAR['spell-scroll-9']['desc'] and '+11' in I.GEAR['spell-scroll-9']['desc']
form=I.catalog_form('Палочка огненных шаров')
assert form['charges_max']=='7' and form['recharge']=='1к6+1' and form['charge_risk']=='1' and form['attunement']=='1'
assert 'charges_max' not in I.catalog_form('Зелье полёта') and I.catalog_form('Палочка секретов').get('attunement') is None
form=I.catalog_form('Посох лечения')
assert form['charges_max']=='10' and form['recharge']=='1к6+4' and form['attunement']=='1' and form['kind']=='weapon' and form['notes']
assert 'notes' not in I.catalog_form('Посох магов') and I.catalog_form('Посох магов')['charge_risk']==''   # 2000+ знаков — по ссылке
print('ALL OK: 264 entries, bundle units, tool identity, full net rules, SRD potions, scrolls, wands and staffs')
print('ALL OK')
