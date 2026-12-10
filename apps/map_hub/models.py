from django.db import models

from apps.directory.models import Zone


class Landmark(models.Model):
    """Sitios históricos, educativos, culturales y de transporte de Hurlingham."""
    LANDMARK_TYPES = [
        ("historico", "Histórico / Patrimonial"),
        ("civico", "Municipio / Edificio Cívico"),
        ("bomberos", "Cuartel de Bomberos"),
        ("policia", "Policía / Comisaría"),
        ("salud", "Salud / Hospital / CAPS"),
        ("iglesia", "Iglesia / Parroquia"),
        ("educacion", "Educación / Escuela / Universidad"),
        ("deporte", "Deporte / Club"),
        ("plaza", "Plaza / Espacio Verde"),
        ("transporte", "Estación de Tren / Transporte"),
        ("cultural", "Centro Cultural / Biblioteca"),
    ]

    name = models.CharField("Nombre del Hito", max_length=120)
    slug = models.SlugField(unique=True, max_length=120)
    landmark_type = models.CharField("Tipo de Hito", max_length=20, choices=LANDMARK_TYPES, default="historico")
    zone = models.ForeignKey(Zone, on_delete=models.SET_NULL, null=True, blank=True, related_name="landmarks")
    address = models.CharField("Dirección / Ubicación", max_length=150)
    latitude = models.DecimalField("Latitud", max_digits=9, decimal_places=6)
    longitude = models.DecimalField("Longitud", max_digits=9, decimal_places=6)
    description = models.TextField("Historia / Reseña")
    VERIFICATION_STATUS_CHOICES = [
        ("auto", "Recopilado de fuentes públicas"),
        ("team", "Revisado por Hurlingham.xyz"),
        ("owner", "Confirmado por la institución"),
    ]

    year_established = models.PositiveIntegerField("Año de Fundación / Inauguración", null=True, blank=True)
    icon_name = models.CharField("Icono", max_length=40, default="landmark")
    order = models.PositiveIntegerField("Orden", default=0)
    verification_status = models.CharField(
        "Estado de verificación",
        max_length=12,
        choices=VERIFICATION_STATUS_CHOICES,
        default="team",
    )
    verified_at = models.DateField("Última verificación", null=True, blank=True)
    locked_from_staging = models.BooleanField(
        "Protegido contra sync automático",
        default=False,
        help_text="Se activa al editar desde Admin para evitar que data/staging sobrescriba cambios manuales.",
    )

    class Meta:
        verbose_name = "Hito Emblemático"
        verbose_name_plural = "Hitos Emblemáticos"
        ordering = ["order", "name"]

    def __str__(self):
        return f"{self.name} ({self.get_landmark_type_display()})"

    def save(self, *args, **kwargs):
        if self.latitude is not None and self.longitude is not None and not self.zone_id:
            from apps.core.geo import resolve_locality_slug

            resolved = resolve_locality_slug(self.latitude, self.longitude)
            if resolved:
                self.zone = Zone.objects.filter(slug=resolved).first()
        super().save(*args, **kwargs)


class MapMessage(models.Model):
    """Mensajes, recuerdos, recomendaciones y saludos anclados por los vecinos en el mapa."""
    CATEGORY_CHOICES = [
        ("saludo", "💬 Saludo / Comentario"),
        ("recuerdo", "📜 Recuerdo / Historia local"),
        ("recomendacion", "💡 Recomendación vecinal"),
        ("aviso", "📢 Aviso comunitario"),
    ]

    author_name = models.CharField("Nombre o Apodo", max_length=60, default="Vecino/a de Hurlingham")
    category = models.CharField("Tipo de Mensaje", max_length=20, choices=CATEGORY_CHOICES, default="saludo")
    message = models.TextField("Mensaje")
    
    latitude = models.DecimalField("Latitud", max_digits=9, decimal_places=6)
    longitude = models.DecimalField("Longitud", max_digits=9, decimal_places=6)
    zone = models.ForeignKey(Zone, on_delete=models.SET_NULL, null=True, blank=True, related_name="messages")
    
    # Moderación
    is_approved = models.BooleanField("Aprobado / Visible", default=True)
    ip_address = models.GenericIPAddressField("Dirección IP", null=True, blank=True)
    
    created_at = models.DateTimeField("Fecha de Publicación", auto_now_add=True)

    class Meta:
        verbose_name = "Mensaje en el Mapa"
        verbose_name_plural = "Mensajes en el Mapa"
        ordering = ["-created_at"]

    def __str__(self):
        return f"[{self.get_category_display()}] {self.author_name}: {self.message[:40]}..."
