from django.db import models


class CommunitySubmission(models.Model):
    """
    Solicitudes ciudadanas para sumar comercios, emprendimientos, profesionales,
    movidas comunitarias, eventos de agenda o noticias locales.
    Requiere moderación antes de publicarse en el sitio.
    """
    SUBMISSION_TYPES = [
        ("comercio", "🛍️ Comercio a la calle / Negocio"),
        ("emprendimiento", "💡 Emprendimiento / Productor"),
        ("profesional", "💼 Profesional u Oficio"),
        ("grupo", "♟️ Grupo o Movida Vecinal"),
        ("evento", "📅 Evento / Agenda"),
        ("noticia", "📰 Noticia o Novedad"),
        ("correccion", "🛠️ Reportar dato incorrecto / cerró"),
    ]

    STATUS_CHOICES = [
        ("pendiente", "⏳ Pendiente de revisión"),
        ("aprobado", "✅ Aprobado y publicado"),
        ("descartado", "❌ Descartado"),
    ]

    submission_type = models.CharField("Tipo de propuesta", max_length=20, choices=SUBMISSION_TYPES)
    title = models.CharField("Nombre o Título", max_length=180, help_text="Nombre del comercio, profesional, grupo, evento o noticia")
    
    applicant_name = models.CharField("Tu nombre", max_length=100)
    applicant_contact = models.CharField("Tu contacto (WhatsApp / Tel / Email)", max_length=120, help_text="Para poder avisarte cuando esté publicado o si falta algún dato")
    
    zone = models.ForeignKey("directory.Zone", on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Barrio / Localidad")
    category_text = models.CharField("Rubro o Categoría", max_length=100, blank=True, help_text="Ej: Gastronomía, Salud, Deporte, Ajedrez, etc.")
    address = models.CharField("Dirección o Punto de encuentro", max_length=200, blank=True, help_text="Ej: Av. Jauretche 1020 o Plaza Ravenscroft")
    
    whatsapp = models.CharField("WhatsApp público", max_length=50, blank=True, help_text="Para que los vecinos te contacten")
    instagram = models.CharField("Usuario de Instagram", max_length=80, blank=True, help_text="Ej: mi_emprendimiento")
    website_url = models.URLField("Sitio Web o Enlace", blank=True)
    
    # Campos específicos para noticias y enlaces externos
    source_name = models.CharField("Fuente o Medio", max_length=120, blank=True, help_text="Ej: Diario Anticipos, La Ciudad Web, UNAHUR")
    source_url = models.URLField("Enlace a la noticia / Nota original", blank=True, help_text="Link directo al medio o sitio web externo")
    
    # Campos específicos para eventos
    event_date = models.DateField("Fecha del evento", null=True, blank=True)
    
    description = models.TextField("Descripción / Detalles", help_text="Contanos qué ofrecen, días y horarios, cómo participar, etc.")
    schedule_or_date = models.CharField("Horarios / Frecuencia o Fecha del evento", max_length=150, blank=True, help_text="Ej: Lun a Sáb 9 a 20 hs / Sábado 15 de marzo 18 hs")
    price_info = models.CharField("Precios / ¿Es gratis?", max_length=100, blank=True, help_text="Ej: Entrada libre y gratuita / Precios accesibles")
    tags_text = models.CharField("Etiquetas sugeridas", max_length=200, blank=True, help_text="Ej: sin tacc, cafe, ajedrez, delivery")
    
    business_slug = models.SlugField("Comercio reportado (slug)", max_length=100, blank=True, help_text="Se completa solo cuando el reporte viene desde la ficha de un comercio")
    status = models.CharField("Estado", max_length=20, choices=STATUS_CHOICES, default="pendiente")
    admin_notes = models.TextField("Notas internas del administrador", blank=True)
    created_at = models.DateTimeField("Fecha de envío", auto_now_add=True)
    processed_at = models.DateTimeField("Fecha de moderación", null=True, blank=True)

    class Meta:
        verbose_name = "Solicitud Comunitaria"
        verbose_name_plural = "Solicitudes Comunitarias"
        ordering = ["-created_at"]

    def __str__(self):
        return f"[{self.get_submission_type_display()}] {self.title} ({self.get_status_display()})"


class DataSyncState(models.Model):
    """Estado del último sync automático de data/staging hacia la base de datos (Zero-SSH)."""

    key = models.CharField("Clave", max_length=64, unique=True)
    content_hash = models.CharField("Hash SHA-256", max_length=64)
    summary = models.TextField("Resumen", blank=True)
    synced_at = models.DateTimeField("Última sincronización", auto_now=True)

    class Meta:
        verbose_name = "Estado de Sincronización"
        verbose_name_plural = "Estados de Sincronización"

    def __str__(self):
        return f"{self.key} ({self.content_hash[:12]} @ {self.synced_at:%Y-%m-%d %H:%M})"

