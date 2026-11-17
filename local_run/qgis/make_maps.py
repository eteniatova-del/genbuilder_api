# Скрипт для консоли Python в QGIS: строит карту каждого эксперимента с легендой, масштабной линейкой и подписью
# и сохраняет PNG и проект .qgz. Запуск: exec(open('<папка>/make_maps.py', encoding='utf-8').read())
import os
from qgis.core import (QgsProject, QgsVectorLayer, QgsCoordinateReferenceSystem, QgsFillSymbol, QgsMarkerSymbol,
    QgsUnitTypes, QgsCategorizedSymbolRenderer, QgsRendererCategory, QgsProperty, QgsSymbolLayer, QgsPrintLayout,
    QgsLayoutItemMap, QgsLayoutItemLegend, QgsLayoutItemLabel, QgsLayoutItemScaleBar, QgsLayoutPoint, QgsLayoutSize,
    QgsLayoutExporter, QgsLayoutItemPage, QgsLegendStyle, QgsTextFormat, QgsRectangle, QgsLayerTree)
from qgis.PyQt.QtGui import QColor, QFont
from qgis.PyQt.QtCore import QSizeF

BASE = os.path.dirname(os.path.abspath(globals().get('__file__', ''))) if '__file__' in globals() else BASE_DIR
TITLES = {
 'exp4': 'Эксперимент 4: 9 826 жителей (расчёт по СП), проезды minimal, смешанная парковка вдоль проездов',
 'exp5': 'Эксперимент 5: 17 000 жителей, проезды minimal, смешанная парковка вдоль проездов',
 'exp4r': 'Эксперимент 4 (повтор): 9 826 жителей, доработанный алгоритм (петлевые проезды, резерв коридоров и площадок сервисов)',
 'exp5r': 'Эксперимент 5 (повтор): 17 000 жителей, доработанный алгоритм, seed 11',
 'exp6r': 'Эксперимент 6 (повтор): 17 000 жителей, петлевые проезды, доработанный алгоритм, seed 11',
 'exp7r': 'Эксперимент 7 (повтор): 17 000 жителей, подземная парковка, схема free, доработанный алгоритм, seed 11',
 'exp5m': 'Эксперимент 5 (повтор, minimal): 17 000 жителей, проезды minimal, доработанный алгоритм, seed 11',
 'exp6': 'Эксперимент 6: 17 000 жителей, петлевые проезды (loop), смешанная парковка вдоль проездов',
 'exp7': 'Эксперимент 7: 17 000 жителей, петлевые проезды, подземная парковка, схема free',
}
RU = {'roads': 'Проезды', 'buildings': 'Здания', 'parking': 'Наземные парковки', 'trees': 'Деревья (крона 15 м)',
      'shrubs': 'Кустарники', 'greenery': 'Газон'}
CROWN = 15.0
crs = QgsCoordinateReferenceSystem('EPSG:32636')
os.makedirs(os.path.join(BASE, 'png'), exist_ok=True)

def fsym(c, ow='0.1'):
    return QgsFillSymbol.createSimple({'color': c, 'outline_color': '#333333', 'outline_width': ow})

def build(exp):
    project = QgsProject.instance()
    project.clear()
    project.setCrs(crs)
    D = os.path.join(BASE, exp)
    L = {}
    for name, color in [('buildings', '#d99a6c'), ('greenery', '#e3efd6'), ('parking', '#8fb4e8'), ('roads', '#555555')]:
        path = os.path.join(D, name + '.geojson')
        if name == 'greenery':
            lawn = QgsVectorLayer(os.path.join(D, 'lawns.geojson') if os.path.exists(os.path.join(D, 'lawns.geojson')) else path, 'greenery', 'ogr'); lawn.setSubsetString("kind = 'lawn'")
            lawn.setRenderer(lawn.renderer().clone()); lawn.renderer().setSymbol(QgsFillSymbol.createSimple({'color': color, 'outline_style': 'no'}))
            L['greenery'] = lawn
            tr = QgsVectorLayer(os.path.join(D, 'plants.geojson') if os.path.exists(os.path.join(D, 'plants.geojson')) else path, 'trees', 'ogr'); tr.setSubsetString("kind = 'tree'")
            s = QgsMarkerSymbol.createSimple({'name': 'circle', 'color': '#4f9a3a', 'outline_color': '#2f6a22'})
            s.setSizeUnit(QgsUnitTypes.RenderMapUnits); s.setSize(CROWN); s.setOpacity(0.55)
            tr.renderer().setSymbol(s); L['trees'] = tr
            sh = QgsVectorLayer(os.path.join(D, 'plants.geojson') if os.path.exists(os.path.join(D, 'plants.geojson')) else path, 'shrubs', 'ogr'); sh.setSubsetString("kind = 'shrub'")
            ss = QgsMarkerSymbol.createSimple({'name': 'circle', 'color': '#7fb04a', 'outline_color': '#4d7a26'})
            ss.setSizeUnit(QgsUnitTypes.RenderMapUnits); ss.setSize(1.5)
            ss.symbolLayer(0).setDataDefinedProperty(QgsSymbolLayer.PropertySize, QgsProperty.fromField('crown_d_m'))
            sh.renderer().setSymbol(ss); L['shrubs'] = sh
        else:
            lyr = QgsVectorLayer(path, name, 'ogr')
            if name == 'buildings':
                cats = [QgsRendererCategory('surface', fsym('#f08c2e'), 'Жилой дом, парковка только наземная'),
                        QgsRendererCategory('mixed', fsym('#c0601a'), 'Жилой дом, парковка подземная и наземная'),
                        QgsRendererCategory('underground', fsym('#7a3a10'), 'Жилой дом, парковка подземная'),
                        QgsRendererCategory('none', fsym('#9b6bb5'), 'Сервис (школа, детский сад, поликлиника)')]
                lyr.setRenderer(QgsCategorizedSymbolRenderer('parking_class', cats))
            else:
                lyr.renderer().setSymbol(fsym(color))
            L[name] = lyr
    order = ['roads', 'buildings', 'parking', 'trees', 'shrubs', 'greenery']
    for n in order:
        L[n].setName(RU[n]); project.addMapLayer(L[n], False)
    root = project.layerTreeRoot()
    for n in order:
        root.addLayer(L[n])
    project.setCrs(crs)
    from qgis.core import QgsCoordinateTransform
    ext = QgsCoordinateTransform(L['buildings'].crs(), crs, project).transformBoundingBox(L['buildings'].extent())
    ext.grow(45)
    # макет A4 альбомный
    lay = QgsPrintLayout(project); lay.initializeDefaults(); lay.setName(exp)
    page = lay.pageCollection().page(0); page.setPageSize('A4', QgsLayoutItemPage.Landscape)
    m = QgsLayoutItemMap(lay); m.attemptMove(QgsLayoutPoint(8, 16, QgsUnitTypes.LayoutMillimeters))
    m.attemptResize(QgsLayoutSize(200, 178, QgsUnitTypes.LayoutMillimeters))
    m.setCrs(crs); m.setLayers([L[n] for n in order]); m.zoomToExtent(ext); m.setFrameEnabled(True)
    lay.addLayoutItem(m)
    print('v3', exp, 'ext', ext.toString(0), 'layer crs', L['buildings'].crs().authid(), 'valid', [L[n].isValid() for n in order], 'map extent', m.extent().toString(0), 'scale', round(m.scale()), 'size', m.rect().width(), m.rect().height())
    t = QgsLayoutItemLabel(lay); t.setText(TITLES[exp]); f = QFont('Arial', 11); f.setBold(True)
    tf = QgsTextFormat(); tf.setFont(f); tf.setSize(11); t.setTextFormat(tf)
    t.attemptMove(QgsLayoutPoint(8, 5, QgsUnitTypes.LayoutMillimeters)); t.attemptResize(QgsLayoutSize(280, 9, QgsUnitTypes.LayoutMillimeters))
    lay.addLayoutItem(t)
    lg = QgsLayoutItemLegend(lay); lg.setLinkedMap(m); lg.setAutoUpdateModel(True)
    lg.setLegendFilterByMapEnabled(True); lg.setTitle('Условные обозначения')
    lg.setStyleFont(QgsLegendStyle.Title, QFont('Arial', 10)); lg.setStyleFont(QgsLegendStyle.SymbolLabel, QFont('Arial', 8)); lg.setStyleFont(QgsLegendStyle.Subgroup, QFont('Arial', 9, QFont.Bold)); lg.setStyleFont(QgsLegendStyle.Group, QFont('Arial', 9, QFont.Bold))
    lg.attemptMove(QgsLayoutPoint(212, 16, QgsUnitTypes.LayoutMillimeters))
    lay.addLayoutItem(lg)
    sb = QgsLayoutItemScaleBar(lay); sb.setLinkedMap(m); sb.setStyle('Single Box'); sb.setUnits(QgsUnitTypes.DistanceMeters)
    sb.setNumberOfSegments(4); sb.setNumberOfSegmentsLeft(0); sb.setUnitsPerSegment(50); sb.setUnitLabel('м')
    sb.attemptMove(QgsLayoutPoint(212, 190, QgsUnitTypes.LayoutMillimeters))
    lay.addLayoutItem(sb)
    lay.setReferenceMap(m)
    project.layoutManager().addLayout(lay)
    out = os.path.join(BASE, 'png', exp + '_qgis.png')
    ex = QgsLayoutExporter(lay); st = QgsLayoutExporter.ImageExportSettings(); st.dpi = 200
    res = ex.exportToImage(out, st)
    project.write(os.path.join(BASE, exp + '.qgz'))
    print(exp, 'экспорт:', res, out)

for e in globals().get('ONLY', list(TITLES)):
    build(e)
