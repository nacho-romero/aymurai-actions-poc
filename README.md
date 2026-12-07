# Prueba de AymurAI con datos ficticios

El workflow de GitHub Actions ejecuta la imagen oficial de AymurAI en CPU. Envía una resolución ficticia a la API, cuenta detecciones, exporta la versión redactada y verifica el PDF resultante. La API escucha en localhost dentro del runner.

La prueba se ejecuta al publicar cambios en `main` y se puede repetir desde **Actions → AymurAI con un PDF ficticio → Run workflow**. El PDF exportado, cuando existe, queda disponible como artefacto durante siete días.

El verificador busca valores residuales y comprueba la conservación de tres fragmentos del caso. Un fallo puede indicar una omisión del detector, un problema al exportar o que el PDF conserva información del documento original. Los archivos de este repositorio son exclusivamente sintéticos.

[Proyecto AymurAI](https://github.com/AymurAI/backend)
