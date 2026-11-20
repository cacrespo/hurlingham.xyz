from django.db import models
from django.utils.text import slugify


class Zone(models.Model):
    """Localities and neighborhoods within Hurlingham."""
    LOCALITY_CHOICES = [
        ("hurlingham", "Hurlingham Centro"),
        ("tesei", "Villa Tesei"),
        ("morris", "William Morris"),
    ]

    name = models.CharField("Nombre del Barrio / Zona", max_length=100)
    slug = models.SlugField(unique=True, max_length=100)
    locality = models.CharField("Localidad Principal", max_length=20, choices=LOCALITY_CHOICES, default="hurlingham")
    description = models.TextField("Descripción / Historia breve", blank=True)
    center_lat = models.DecimalField("Latitud Central", max_digits=9, decimal_places=6, null=True, blank=True)
    center_lng = models.DecimalField("Longitud Central", max_digits=9, decimal_places=6, null=True, blank=True)

    class Meta:
        verbose_name = "Zona / Barrio"
        verbose_name_plural = "Zonas y Barrios"
        ordering = ["locality", "name"]

    def __str__(self):
        return f"{self.name} ({self.get_locality_display()})"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class Category(models.Model):
    """Rubros de comercios y servicios."""
    name = models.CharField("Nombre de Categoría", max_length=80)
    slug = models.SlugField(unique=True, max_length=80)
    icon = models.CharField("Icono Lucide/Bootstrap", max_length=50, default="store", help_text="Nombre de icono (ej: coffee, pizza, heart-pulse, shopping-bag)")
    badge_color = models.CharField("Color de Badge", max_length=30, default="emerald", help_text="Color Tailwind (ej: emerald, amber, rose, sky, indigo)")
    order = models.PositiveIntegerField("Orden de visualización", default=0)

    class Meta:
        verbose_name = "Categoría de Negocio"
        verbose_name_plural = "Categorías de Negocios"
        ordering = ["order", "name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class Business(models.Model):
    """Negocios, comercios y servicios del partido de Hurlingham."""
    name = models.CharField("Nombre del Comercio", max_length=150)
    slug = models.SlugField(unique=True, max_length=160)
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, related_name="businesses", verbose_name="Rubro")
    zone = models.ForeignKey(Zone, on_delete=models.SET_NULL, null=True, related_name="businesses", verbose_name="Barrio / Zona")
    
    address = models.CharField("Dirección / Altura", max_length=200, help_text="Ej: Av. Jauretche 1024, Hurlingham")
    latitude = models.DecimalField("Latitud", max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField("Longitud", max_digits=9, decimal_places=6, null=True, blank=True)
    
    phone = models.CharField("Teléfono", max_length=40, blank=True)
    whatsapp = models.CharField("WhatsApp para Pedidos", max_length=40, blank=True, help_text="Número con código de país/área sin +, ej: 5491112345678")
    instagram = models.CharField("Usuario Instagram", max_length=80, blank=True, help_text="Sin el @, ej: facu.tortas")
    website_url = models.URLField("Sitio Web Externo", blank=True)
    subsite_url = models.URLField("Subdominio .hurlingham.xyz", blank=True, help_text="Ej: https://facu.hurlingham.xyz")
    
    description = models.TextField("Descripción del Negocio", blank=True)
    hours_text = models.CharField("Horarios de Atención", max_length=150, blank=True, help_text="Ej: Mar a Sáb 9 a 20 hs / Dom 10 a 14 hs")
    has_delivery = models.BooleanField("¿Tiene Delivery?", default=False)
    
    # Monetización / Destacados
    is_featured = models.BooleanField("¿Comercio Destacado?", default=False, help_text="Aparece con pin especial y en la portada")
    is_verified = models.BooleanField("¿Comercio Verificado?", default=False)
    is_active = models.BooleanField("Activo / Visible", default=True)
    
    created_at = models.DateTimeField("Fecha de creación", auto_now_add=True)
    updated_at = models.DateTimeField("Última actualización", auto_now=True)

    class Meta:
        verbose_name = "Comercio / Negocio"
        verbose_name_plural = "Comercios y Negocios"
        ordering = ["-is_featured", "name"]

    def __str__(self):
        return f"{self.name} - {self.zone.name if self.zone else 'Hurlingham'}"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    @property
    def whatsapp_url(self):
        """Builds a formatted WhatsApp click-to-chat URL."""
        if not self.whatsapp:
            return None
        clean_num = "".join(filter(str.isdigit, self.whatsapp))
        msg = f"¡Hola {self.name}! Te escribo desde el directorio de Hurlingham.xyz."
        import urllib.parse
        encoded_msg = urllib.parse.quote(msg)
        return f"https://wa.me/{clean_num}?text={encoded_msg}"
