from django.db import models
from django.utils.text import slugify


class Zone(models.Model):
    """Localities within Hurlingham."""
    LOCALITY_CHOICES = [
        ("hurlingham", "Hurlingham"),
        ("tesei", "Villa Tesei"),
        ("morris", "W. C. Morris"),
    ]

    name = models.CharField("Nombre de la Localidad", max_length=100)
    slug = models.SlugField(unique=True, max_length=100)
    locality = models.CharField("Localidad Principal", max_length=20, choices=LOCALITY_CHOICES, default="hurlingham")
    description = models.TextField("Descripción / Historia breve", blank=True)
    center_lat = models.DecimalField("Latitud Central", max_digits=9, decimal_places=6, null=True, blank=True)
    center_lng = models.DecimalField("Longitud Central", max_digits=9, decimal_places=6, null=True, blank=True)

    class Meta:
        verbose_name = "Zona / Localidad"
        verbose_name_plural = "Zonas y Localidades"
        ordering = ["id"]

    def __str__(self):
        return self.name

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


class Tag(models.Model):
    """Etiquetas temáticas transversales para búsquedas específicas."""
    name = models.CharField("Nombre del Tag", max_length=50, unique=True, help_text="Ej: Sin TACC, Ajedrez, Pet Friendly, Urgencias, Electricista")
    slug = models.SlugField(unique=True, max_length=60)

    class Meta:
        verbose_name = "Etiqueta / Tag"
        verbose_name_plural = "Etiquetas / Tags"
        ordering = ["name"]

    def __str__(self):
        return f"#{self.name}"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class Business(models.Model):
    """Negocios, comercios, emprendimientos y profesionales del partido de Hurlingham."""
    ENTITY_TYPE_CHOICES = [
        ("comercio", "🛍️ Comercio a la calle / Negocio"),
        ("emprendimiento", "💡 Emprendimiento / Productor"),
        ("profesional", "💼 Profesional u Oficio"),
    ]

    name = models.CharField("Nombre del Comercio o Profesional", max_length=150)
    slug = models.SlugField(unique=True, max_length=160)
    entity_type = models.CharField("Tipo de Entidad", max_length=20, choices=ENTITY_TYPE_CHOICES, default="comercio")
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, related_name="businesses", verbose_name="Rubro")
    zone = models.ForeignKey(Zone, on_delete=models.SET_NULL, null=True, related_name="businesses", verbose_name="Barrio / Zona")
    tags = models.ManyToManyField(Tag, blank=True, related_name="businesses", verbose_name="Etiquetas / Tags")
    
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


class CommunityGroup(models.Model):
    """Movidas, clubes de intereses, talleres abiertos y grupos vecinales que convocan gente."""
    GROUP_TYPE_CHOICES = [
        ("juegos", "♟️ Juegos de Mesa & Estrategia"),
        ("deporte", "🏃 Deporte, Running & Salud"),
        ("cultura", "🎭 Cultura, Arte & Lectura"),
        ("mascotas", "🐾 Rescate & Cuidado Animal"),
        ("solidario", "🤝 Solidario & Vecinal"),
        ("ecologia", "🌱 Huerta, Ecología & Naturaleza"),
        ("otro", "✨ Otro"),
    ]

    name = models.CharField("Nombre del Grupo o Movida", max_length=150, help_text="Ej: Juntadas de Ajedrez de Hurlingham, Grupo de Running Ravenscroft")
    slug = models.SlugField(unique=True, max_length=160)
    group_type = models.CharField("Tipo de Actividad", max_length=20, choices=GROUP_TYPE_CHOICES, default="otro")
    zone = models.ForeignKey(Zone, on_delete=models.SET_NULL, null=True, blank=True, related_name="community_groups", verbose_name="Localidad")
    
    meeting_place = models.CharField("Punto de Encuentro", max_length=180, help_text="Ej: Plaza Ravenscroft (mesas de cemento), Club El Retiro")
    meeting_schedule = models.CharField("Días y Horarios Habituales", max_length=150, help_text="Ej: Todos los sábados de 16 a 19 hs / Martes y Jueves 19 hs")
    description = models.TextField("Descripción / De qué se trata", help_text="Explicá cómo sumarse, qué llevar, si es abierto a principiantes, etc.")
    
    is_free = models.BooleanField("¿Participación libre y gratuita?", default=True)
    cost_detail = models.CharField("Detalle de arancel o bono voluntario (si aplica)", max_length=100, blank=True)
    
    contact_name = models.CharField("Coordinador / Contacto", max_length=100, blank=True)
    whatsapp = models.CharField("WhatsApp del Grupo / Coordinador", max_length=40, blank=True)
    instagram = models.CharField("Instagram del Grupo", max_length=80, blank=True)
    link_url = models.URLField("Enlace externo / Comunidad", blank=True)
    
    tags = models.ManyToManyField(Tag, blank=True, related_name="community_groups", verbose_name="Etiquetas / Tags")
    is_active = models.BooleanField("Activo / Visible", default=True)
    is_featured = models.BooleanField("¿Destacado en portada?", default=False)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Movida / Grupo Comunitario"
        verbose_name_plural = "Movidas y Grupos Comunitarios"
        ordering = ["-is_featured", "name"]

    def __str__(self):
        return f"{self.name} ({self.get_group_type_display()})"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    @property
    def whatsapp_url(self):
        if not self.whatsapp:
            return None
        clean_num = "".join(filter(str.isdigit, self.whatsapp))
        msg = f"¡Hola! Te escribo desde Hurlingham.xyz por la movida comunitaria '{self.name}'."
        import urllib.parse
        encoded_msg = urllib.parse.quote(msg)
        return f"https://wa.me/{clean_num}?text={encoded_msg}"
