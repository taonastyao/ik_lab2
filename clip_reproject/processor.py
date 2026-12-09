# -*- coding: utf-8 -*-
import os
import processing
from qgis.core import QgsVectorLayer, QgsProject, QgsMessageLog, Qgis

class Processor:
    def __init__(self, params):
        self.params = params

    def process(self):
        QgsMessageLog.logMessage("Запуск процесса обработки", 'ClipReproject', Qgis.Info)
        osm_folder = self.params.get('osm_folder')
        adm_file = self.params.get('adm_file')
        field_name = self.params.get('field_name')
        field_value = self.params.get('field_value')
        output_folder = self.params.get('output_folder')

        adm_layer = QgsVectorLayer(adm_file, "administrative_boundary", "ogr")
        if not adm_layer.isValid():
            raise Exception("Не удалось открыть файл административных границ.")

        selected = self._get_selected_boundary(adm_layer, field_name, field_value)
        target_crs = selected.crs()
        if not target_crs.isValid():
            raise Exception("Не удалось определить систему координат слоя границ.")

        os.makedirs(output_folder, exist_ok=True)
        processed_count = self._process_shp_files(osm_folder, selected, target_crs, output_folder)
        QgsMessageLog.logMessage("Обработка успешно завершена", 'ClipReproject', Qgis.Info)
        return processed_count

    def _get_selected_boundary(self, adm_layer, field_name, field_value):
        if field_name and field_value:
            field_names = [f.name() for f in adm_layer.fields()]
            if field_name not in field_names:
                raise Exception(f"В слое границ нет поля '{field_name}'.")

            safe_value = field_value.replace("'", "''")
            expression = f"\"{field_name}\" = '{safe_value}'"
            adm_layer.selectByExpression(expression)
            
            if adm_layer.selectedFeatureCount() == 0:
                raise Exception("По заданному значению территория не найдена.")
        else:
            adm_layer.selectAll()

        return processing.run("native:saveselectedfeatures", {"INPUT": adm_layer, "OUTPUT": "TEMPORARY_OUTPUT"})["OUTPUT"]

    def _process_shp_files(self, osm_folder, selected, target_crs, output_folder):
        processed_count = 0
        for file_name in os.listdir(osm_folder):
            if not file_name.lower().endswith(".shp"):
                continue
            QgsMessageLog.logMessage(f"Обработка файла: {file_name}", 'ClipReproject', Qgis.Info)
            input_path = os.path.join(osm_folder, file_name)
            layer = QgsVectorLayer(input_path, file_name, "ogr")
            if not layer.isValid():
                continue

            base_name = os.path.splitext(file_name)[0]
            clipped_path = os.path.join(output_folder, base_name + "_clip.gpkg")
            final_path = os.path.join(output_folder, base_name + "_gsk2011.gpkg")

            processing.run("native:clip", {"INPUT": layer, "OVERLAY": selected, "OUTPUT": clipped_path})
            processing.run("native:reprojectlayer", {"INPUT": clipped_path, "TARGET_CRS": target_crs, "OUTPUT": final_path})

            result_layer = QgsVectorLayer(final_path, base_name + "_gsk2011", "ogr")
            if result_layer.isValid():
                QgsProject.instance().addMapLayer(result_layer)
                processed_count += 1
                
            if os.path.exists(clipped_path):
                try:
                    os.remove(clipped_path)
                except OSError:
                    pass
        return processed_count
