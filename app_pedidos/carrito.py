"""Funciones para manejar el carrito de compras y citas guardado en la sesión."""

from decimal import Decimal

from app_catalogo.models import Producto

CLAVE_SESION = "carrito"
CLAVE_CITAS = "citas_carrito"


def leer(request):
    return request.session.get(CLAVE_SESION, {})


def guardar(request, carrito):
    request.session[CLAVE_SESION] = carrito
    request.session.modified = True


def cantidad_de(request, producto_id):
    return leer(request).get(str(producto_id), 0)


def agregar(request, producto_id, cantidad=1):
    carrito = leer(request)
    clave = str(producto_id)
    carrito[clave] = carrito.get(clave, 0) + cantidad
    guardar(request, carrito)


def fijar(request, producto_id, cantidad):
    """Deja el producto con exactamente 'cantidad' unidades (0 lo elimina)."""
    carrito = leer(request)
    clave = str(producto_id)
    if cantidad <= 0:
        carrito.pop(clave, None)
    else:
        carrito[clave] = cantidad
    guardar(request, carrito)


def quitar(request, producto_id):
    fijar(request, producto_id, 0)


def vaciar(request):
    guardar(request, {})


def cantidad_total(request):
    return sum(leer(request).values())


def detallar(request):
    """Devuelve (items, total) consultando los productos reales en la base de datos."""
    carrito = leer(request)
    ids = [int(clave) for clave in carrito]
    productos = Producto.objects.filter(id__in=ids)

    items = []
    total = Decimal("0")
    for producto in productos:
        cantidad = carrito[str(producto.id)]
        subtotal = producto.precio * cantidad
        items.append({"producto": producto, "cantidad": cantidad, "subtotal": subtotal})
        total += subtotal
    return items, total


def leer_citas(request):
    return request.session.get(CLAVE_CITAS, [])


def guardar_citas(request, ids):
    request.session[CLAVE_CITAS] = list(dict.fromkeys(int(i) for i in ids))
    request.session.modified = True


def agregar_cita(request, cita_id):
    ids = leer_citas(request)
    cita_id = int(cita_id)
    if cita_id not in ids:
        ids.append(cita_id)
        guardar_citas(request, ids)


def quitar_cita(request, cita_id):
    cita_id = int(cita_id)
    ids = [i for i in leer_citas(request) if i != cita_id]
    guardar_citas(request, ids)


def vaciar_citas(request):
    guardar_citas(request, [])


def detallar_citas(request):
    """Devuelve (citas, total_citas) validando citas activas del usuario."""
    from app_agenda.models import Cita

    if not request.user.is_authenticated:
        return [], Decimal("0")

    ids = leer_citas(request)
    if not ids:
        return [], Decimal("0")

    citas_qs = (
        Cita.objects.filter(id__in=ids, cliente=request.user)
        .exclude(estado="CANCELADA")
        .select_related("servicio", "mascota")
    )
    citas_lista = list(citas_qs)

    ids_validos = [c.id for c in citas_lista]
    if ids_validos != ids:
        guardar_citas(request, ids_validos)

    total_citas = sum((c.servicio.precio for c in citas_lista), Decimal("0"))
    return citas_lista, total_citas


def entero(valor, defecto=1):
    """Convierte a entero un dato recibido del formulario; si no es válido devuelve 'defecto'."""
    try:
        return int(valor)
    except (TypeError, ValueError):
        return defecto