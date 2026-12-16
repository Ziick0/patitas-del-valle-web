from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django.contrib.auth import authenticate, get_user_model, login, logout

from .models import Mascota, Perfil
from .permisos import crear_roles
Usuario = get_user_model()

CAMPOS_REGISTRO = (
    "username",
    "first_name",
    "last_name",
    "email",
    "telefono",
    "direccion",
    "barrio",
)


def validar_registro(datos, password, password2):
    """Devuelve una lista con los mensajes de error (vacía si todo está bien)."""
    errores = []

    if not datos["username"]:
        errores.append("El nombre de usuario es obligatorio.")
    elif len(datos["username"]) > 150:
        errores.append("El nombre de usuario no puede superar los 150 caracteres.")
    elif User.objects.filter(username__iexact=datos["username"]).exists():
        errores.append("Ese nombre de usuario ya está en uso.")

    if not datos["first_name"]:
        errores.append("El nombre es obligatorio.")
    elif len(datos["first_name"]) < 2:
        errores.append("El nombre debe tener al menos 2 letras.")

    if not datos["last_name"]:
        errores.append("El apellido es obligatorio.")
    elif len(datos["last_name"]) < 2:
        errores.append("El apellido debe tener al menos 2 letras.")

    correo = datos["email"]
    if not correo:
        errores.append("El correo electrónico es obligatorio.")
    elif "@" not in correo or "." not in correo.split("@")[-1]:
        errores.append("El correo electrónico no es válido.")
    elif User.objects.filter(email__iexact=correo).exists():
        errores.append("Ya existe una cuenta con ese correo electrónico.")

    if not datos["telefono"]:
        errores.append("El teléfono es obligatorio.")
    elif not datos["telefono"].isdigit():
        errores.append("El teléfono debe contener solo números.")
    elif len(datos["telefono"]) != 10:
        errores.append("El teléfono debe tener 10 dígitos.")

    if not datos["barrio"]:
        errores.append("El barrio es obligatorio.")

    if not datos["direccion"]:
        errores.append("La dirección de entrega es obligatoria.")

    if not password:
        errores.append("La contraseña es obligatoria.")
    if not password2:
        errores.append("Debe repetir la contraseña.")

    if password and password2:
        if password != password2:
            errores.append("Las contraseñas no coinciden.")
        else:
            try:
                validate_password(password)
            except ValidationError as error:
                errores.extend(error.messages)

    return errores


def registro(request):
    if request.user.is_authenticated:
        return redirect("inicio")

    errores = []
    datos = {}

    if request.method == "POST":
        datos = {campo: request.POST.get(campo, "").strip() for campo in CAMPOS_REGISTRO}
        password = request.POST.get("password", "")
        password2 = request.POST.get("password2", "")
        errores = validar_registro(datos, password, password2)

        if not errores:
            usuario = User.objects.create_user(
                username=datos["username"],
                email=datos["email"],
                password=password,
                first_name=datos["first_name"],
                last_name=datos["last_name"],
            )
            Perfil.objects.create(
                usuario=usuario,
                telefono=datos["telefono"],
                direccion=datos["direccion"],
                barrio=datos["barrio"],
            )

            cliente, _ = crear_roles()
            usuario.groups.add(cliente)

            login(request, usuario)
            messages.success(
                request,
                f"¡Bienvenido(a), {usuario.first_name} {usuario.last_name}! Su cuenta fue creada correctamente.",
            )
            return redirect("inicio")

    return render(request, "app_usuarios/registro.html", {"errores": errores, "datos": datos})


def iniciar_sesion(request):
    if request.user.is_authenticated:
        return redirect("inicio")

    siguiente = request.POST.get("next") or request.GET.get("next", "")
    error = None

    if request.method == "POST":
        usuario = authenticate(
            request,
            username=request.POST.get("username", "").strip(),
            password=request.POST.get("password", ""),
        )
        if usuario is not None:
            login(request, usuario)
            messages.success(request, f"Hola de nuevo, {usuario.first_name or usuario.username}.")
            destino_seguro = url_has_allowed_host_and_scheme(
                siguiente, allowed_hosts={request.get_host()}, require_https=request.is_secure()
            )
            if siguiente and destino_seguro:
                return redirect(siguiente)
            return redirect("inicio")
        error = "Usuario o contraseña incorrectos."

    return render(request, "app_usuarios/login.html", {"error": error, "siguiente": siguiente})


def olvide_password(request):
    if request.user.is_authenticated:
        return redirect("inicio")

    correo = ""
    error = None

    if request.method == "POST":
        correo = request.POST.get("email", "").strip()
        if not correo:
            error = "El correo electrónico es obligatorio."
        elif "@" not in correo or "." not in correo.split("@")[-1]:
            error = "El correo electrónico no es válido."
        else:
            usuario = User.objects.filter(email__iexact=correo).first()
            if usuario is not None:
                request.session["recuperar_password_user_id"] = usuario.id
                return redirect("restablecer_password")
            error = "No existe ninguna cuenta registrada con ese correo electrónico."

    return render(
        request,
        "app_usuarios/olvide_password.html",
        {"correo": correo, "error": error},
    )


def restablecer_password(request):
    if request.user.is_authenticated:
        return redirect("inicio")

    user_id = request.session.get("recuperar_password_user_id")
    if not user_id:
        messages.warning(request, "Primero ingrese su correo electrónico para validar su cuenta.")
        return redirect("olvide_password")

    usuario = User.objects.filter(id=user_id).first()
    if usuario is None:
        request.session.pop("recuperar_password_user_id", None)
        messages.error(request, "No se encontró el usuario asociado a la solicitud.")
        return redirect("olvide_password")

    errores = []

    if request.method == "POST":
        password = request.POST.get("password", "")
        password2 = request.POST.get("password2", "")

        if not password:
            errores.append("La nueva contraseña es obligatoria.")
        if not password2:
            errores.append("Debe repetir la nueva contraseña.")

        if password and password2:
            if password != password2:
                errores.append("Las contraseñas no coinciden.")
            else:
                try:
                    validate_password(password, user=usuario)
                except ValidationError as error:
                    errores.extend(error.messages)

        if not errores:
            usuario.set_password(password)
            usuario.save(update_fields=["password"])
            request.session.pop("recuperar_password_user_id", None)
            messages.success(
                request,
                "Su contraseña se actualizó correctamente. Ya puede iniciar sesión.",
            )
            return redirect("login")

    return render(
        request,
        "app_usuarios/restablecer_password.html",
        {"usuario": usuario, "errores": errores},
    )


@require_POST
def cerrar_sesion(request):
    logout(request)
    messages.info(request, "Su sesión se cerró correctamente.")
    return redirect("inicio")


@login_required
def perfil(request):
    perfil_cliente, _ = Perfil.objects.get_or_create(usuario=request.user)
    mascotas = Mascota.objects.filter(propietario=request.user)
    return render(request, "app_usuarios/perfil.html", {"perfil": perfil_cliente, "mascotas": mascotas})


@login_required
def nueva_mascota(request):
    errores = []
    datos = {}
    return render(request, "app_usuarios/mascota_form.html")
