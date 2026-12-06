from honorarios_app.specialties.registro import obtener


def get_specialty(name: str):
    return obtener(name).clase()
