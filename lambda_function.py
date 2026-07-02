"""
Registro Cloud Innovation Day - Función Lambda
Tecsup Cloud Academy

Implementa el CRUD de estudiantes inscritos sobre la tabla DynamoDB
'EstudiantesEvento' (clave primaria: id, tipo String).

Diseñado para usarse con API Gateway (REST API - Lambda Proxy Integration),
con una única Lambda que enruta según el método HTTP y el path:

    POST   /estudiantes          -> registrar_estudiante
    GET    /estudiantes          -> listar_estudiantes
    GET    /estudiantes/{id}     -> consultar_estudiante
    DELETE /estudiantes/{id}     -> eliminar_estudiante

Variables de entorno esperadas:
    TABLE_NAME = EstudiantesEvento
"""

import json
import os
import logging
import boto3
from botocore.exceptions import ClientError

logger = logging.getLogger()
logger.setLevel(logging.INFO)

dynamodb = boto3.resource("dynamodb")
TABLE_NAME = os.environ.get("TABLE_NAME", "EstudiantesEvento")
table = dynamodb.Table(TABLE_NAME)

CAMPOS_OBLIGATORIOS = [
    "id", "nombres", "apellidos", "correo", "carrera", "ciclo", "fechaRegistro"
]

HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type",
    "Access-Control-Allow-Methods": "OPTIONS,POST,GET,DELETE",
}


def _respuesta(status_code, body_dict):
    """Construye la respuesta en el formato que espera API Gateway (proxy integration)."""
    return {
        "statusCode": status_code,
        "headers": HEADERS,
        "body": json.dumps(body_dict, ensure_ascii=False),
    }


def registrar_estudiante(body):
    try:
        data = json.loads(body) if body else {}
    except (TypeError, json.JSONDecodeError):
        return _respuesta(400, {"mensaje": "El cuerpo de la solicitud no es un JSON válido"})

    faltantes = [c for c in CAMPOS_OBLIGATORIOS if not data.get(c)]
    if faltantes:
        return _respuesta(400, {
            "mensaje": f"Faltan campos obligatorios: {', '.join(faltantes)}"
        })

    try:
        table.put_item(Item=data)
        logger.info("Estudiante registrado: %s", data["id"])
        return _respuesta(201, {
            "mensaje": "Estudiante registrado correctamente",
            "id": data["id"],
        })
    except ClientError as e:
        logger.error("Error al registrar estudiante: %s", e)
        return _respuesta(500, {"mensaje": "Error interno al registrar el estudiante"})


def listar_estudiantes():
    try:
        resultado = table.scan()
        items = resultado.get("Items", [])

        # Pagina si la tabla tiene más resultados de los que devuelve un solo scan
        while "LastEvaluatedKey" in resultado:
            resultado = table.scan(ExclusiveStartKey=resultado["LastEvaluatedKey"])
            items.extend(resultado.get("Items", []))

        return _respuesta(200, items)
    except ClientError as e:
        logger.error("Error al listar estudiantes: %s", e)
        return _respuesta(500, {"mensaje": "Error interno al listar los estudiantes"})


def consultar_estudiante(estudiante_id):
    try:
        resultado = table.get_item(Key={"id": estudiante_id})
        item = resultado.get("Item")
        if not item:
            return _respuesta(404, {"mensaje": "No se encontró el estudiante solicitado"})
        return _respuesta(200, item)
    except ClientError as e:
        logger.error("Error al consultar estudiante: %s", e)
        return _respuesta(500, {"mensaje": "Error interno al consultar el estudiante"})


def eliminar_estudiante(estudiante_id):
    try:
        resultado = table.get_item(Key={"id": estudiante_id})
        if "Item" not in resultado:
            return _respuesta(404, {"mensaje": "No se encontró el estudiante solicitado"})

        table.delete_item(Key={"id": estudiante_id})
        logger.info("Estudiante eliminado: %s", estudiante_id)
        return _respuesta(200, {"mensaje": "Estudiante eliminado correctamente", "id": estudiante_id})
    except ClientError as e:
        logger.error("Error al eliminar estudiante: %s", e)
        return _respuesta(500, {"mensaje": "Error interno al eliminar el estudiante"})


def lambda_handler(event, context):
    logger.info("Evento recibido: %s", json.dumps(event))

    metodo = event.get("httpMethod")
    path_params = event.get("pathParameters") or {}
    estudiante_id = path_params.get("id")
    body = event.get("body")

    # Soporte para preflight CORS si se consume desde un frontend web
    if metodo == "OPTIONS":
        return _respuesta(200, {"mensaje": "OK"})

    if metodo == "POST" and estudiante_id is None:
        return registrar_estudiante(body)

    if metodo == "GET" and estudiante_id is None:
        return listar_estudiantes()

    if metodo == "GET" and estudiante_id is not None:
        return consultar_estudiante(estudiante_id)

    if metodo == "DELETE" and estudiante_id is not None:
        return eliminar_estudiante(estudiante_id)

    return _respuesta(405, {"mensaje": f"Método no soportado: {metodo}"})
