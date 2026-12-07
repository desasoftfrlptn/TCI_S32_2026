from sqlmodel import Session, select

from app.database import engine
from app.models.usuario import Usuario, RolUsuario
from app.security import hash_password


# Carga los usuarios de demostracion en la base de datos
def crear_usuarios():

    usuarios = [
        {
            "nombre": "Operario Demo",
            "email": "operario@pharmaplant.demo",
            "rol": RolUsuario.OPERARIO,
        },
        {
            "nombre": "Mantenimiento Demo",
            "email": "mantenimiento@pharmaplant.demo",
            "rol": RolUsuario.MANTENIMIENTO,
        },
        {
            "nombre": "Encargado Demo",
            "email": "encargado@pharmaplant.demo",
            "rol": RolUsuario.ENCARGADO,
        },
        {
            "nombre": "Gerencia Demo",
            "email": "gerencia@pharmaplant.demo",
            "rol": RolUsuario.GERENCIA,
        },
    ]

    with Session(engine) as session:

        for datos in usuarios:

            # Verificar si el usuario ya existe
            usuario = session.exec(
                select(Usuario).where(
                    Usuario.email == datos["email"]
                )
            ).first()

            # Crear el usuario si no existe
            if usuario is None:
                usuario = Usuario(
                    nombre=datos["nombre"],
                    email=datos["email"],
                    password_hash=hash_password("Demo1234"),
                    rol=datos["rol"],
                    activo=True,
                )

                session.add(usuario)
                session.commit()
                session.refresh(usuario)

            print(
                f"Usuario: {usuario.nombre} - "
                f"Legajo: {usuario.legajo}"
            )


# Ejecutar la carga de usuarios
if __name__ == "__main__":
    crear_usuarios()