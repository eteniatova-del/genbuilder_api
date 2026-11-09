"""Сводка показателей результата генерации: python metrics.py exp4r exp19 (читает out/<имя>/result.json)."""
import json,sys,collections,re
from pathlib import Path
import geopandas as gpd
HERE=Path(__file__).resolve().parent
A=float(gpd.read_file(HERE/'data'/'site1_blocks.geojson').to_crs(32636).area.sum())  # площадь кварталов участка 1, м2
def m(e):
    r=json.load(open(HERE/'out'/e/'result.json',encoding='utf-8'))
    b=gpd.GeoDataFrame.from_features(r['generated_buildings']['features'],crs=4326).to_crs(32636)
    fp=b.area; fa=fp*b.floors_count
    res=b.service.isna()
    ld=r['landscape_diagnostics']; tot=collections.Counter()
    for bl in ld['blocks']:
        for k in ['permanent_places','guest_placed','trees','shrubs','green_deficit_m2','parking_deficit_surface']: tot[k]+=bl.get(k,0)
    ro=gpd.GeoDataFrame.from_features(r['generated_roads']['features'],crs=4326).to_crs(32636)
    sd=r['service_diagnostics']
    print('==',e)
    print(' жители',b.residents_number.sum(),r['capacity_diagnostics']['residents_requested'],r['capacity_diagnostics']['status'])
    print(' здания',len(b),'жил',res.sum(),'K',round(fp.sum()/A,3),'КИЗ',round(fa.sum()/A,3),'этаж мед',b.floors_count[res].median())
    print(' парк пост',tot['permanent_places'],'под',b.underground_parking_places.sum(),'нзм',b.surface_parking_places.sum(),'гост',b.guest_parking_places.sum(),'деф.нзм',tot['parking_deficit_surface'])
    print(' деревья',tot['trees'],'куст',tot['shrubs'],'деф.озел',tot['green_deficit_m2'],'проезды м2',round(ro.area.sum()))
    print(' сервисы',sd['status'],sd['service_buildings_placed'],{k:v['max_distance_m'] for k,v in sd['access']['services'].items()},sd['unplaced_by_reason'])
    errs=[w['message'][:110] for w in r['warnings'] if w['severity']=='error']
    print(' ERR',len(errs)); [print('   ',x) for x in errs]
    print(' WARN',[w['message'][:70] for w in r['warnings'] if w['severity']!='error'])
for e in sys.argv[1:]: m(e)
