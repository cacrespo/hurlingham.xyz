from django.db import models
from django.utils import timezone
from django.utils.text import slugify

from apps.directory.models import Zone


class NewsArticle(models.Model):
    """Noticias locales y novedades del partido de Hurlingham."""
    title = models.CharField("Título de la Noticia", max_length=220)
    slug = models.SlugField(unique=True, max_length=220)
    summary = models.TextField("Copete / Resumen breve", help_text="2 o 3 oraciones con lo esencial para el vecino")
    content = models.TextField("Cuerpo de la Noticia", blank=True)
    
    source_name = models.CharField("Fuente Original", max_length=100, default="Redacción Hurlingham.xyz")
    source_url = models.URLField("Enlace a Fuente Original", blank=True)
    image_url = models.URLField("URL de Imagen de Portada", blank=True)
    
    zone = models.ForeignKey(Zone, on_delete=models.SET_NULL, null=True, blank=True, related_name="news", verbose_name="Barrio / Localidad")
    
    published_at = models.DateTimeField("Fecha de Publicación", default=timezone.now)
    is_published = models.BooleanField("Publicado / Visible", default=True)
    is_crawled = models.BooleanField("Extraído por Crawler IA", default=False)
    is_event = models.BooleanField("¿Contiene Evento / Actividad?", default=False)
    tags = models.ManyToManyField("directory.Tag", blank=True, related_name="news_articles", verbose_name="Etiquetas / Tags")
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Noticia Local"
        verbose_name_plural = "Noticias Locales"
        ordering = ["-published_at"]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.title)
            self.slug = f"{base_slug[:180]}-{int(timezone.now().timestamp())}"
        super().save(*args, **kwargs)


class ActivityEvent(models.Model):
    """Agenda de actividades, recitales, talleres, ferias y eventos."""
    PRICE_CHOICES = [
        ("gratis", "Gratis / Libre"),
        ("arancelado", "Arancelado / Bono Contribución"),
    ]

    title = models.CharField("Título del Evento", max_length=180)
    slug = models.SlugField(unique=True, max_length=180)
    date_start = models.DateField("Fecha del Evento")
    time_str = models.CharField("Horario", max_length=50, blank=True, help_text="Ej: 18:00 hs / 15:00 a 20:00 hs")
    
    location_name = models.CharField("Nombre del Lugar / Espacio", max_length=150, help_text="Ej: Plaza Ravenscroft, UNAHUR")
    address = models.CharField("Dirección", max_length=180, blank=True)
    zone = models.ForeignKey(Zone, on_delete=models.SET_NULL, null=True, blank=True, related_name="events", verbose_name="Barrio")
    
    price_type = models.CharField("Tipo de Entrada", max_length=20, choices=PRICE_CHOICES, default="gratis")
    price_detail = models.CharField("Detalle de Entrada / Precio", max_length=100, blank=True, help_text="Ej: Entrada libre y gratuita / $2.000")
    
    description = models.TextField("Descripción de la Actividad")
    organizer = models.CharField("Organizador / Responsable", max_length=120, blank=True)
    link_url = models.URLField("Enlace de Inscripción o Info", blank=True)
    tags = models.ManyToManyField("directory.Tag", blank=True, related_name="events", verbose_name="Etiquetas / Tags")
    
    is_published = models.BooleanField("Publicado / Visible", default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Actividad / Evento de Agenda"
        verbose_name_plural = "Agenda de Actividades"
        ordering = ["date_start"]

    def __str__(self):
        return f"{self.title} - {self.date_start.strftime('%d/%m/%Y')}"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = f"{slugify(self.title)}-{self.date_start.strftime('%Y%m%d')}"
        super().save(*args, **kwargs)
