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
    
    # Monetización / Destacados / Confianza
    VERIFICATION_STATUS_CHOICES = [
        ("auto", "Recopilado de fuentes públicas"),
        ("team", "Revisado por Hurlingham.xyz"),
        ("owner", "Confirmado por el titular"),
    ]

    is_featured = models.BooleanField("¿Comercio Destacado?", default=False, help_text="Aparece con pin especial y en la portada")
    is_verified = models.BooleanField("¿Comercio Verificado?", default=False)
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
        if self.latitude is not None and self.longitude is not None and not self.zone_id:
            from apps.core.geo import resolve_locality_slug

            resolved = resolve_locality_slug(self.latitude, self.longitude)
            if resolved:
                self.zone = Zone.objects.filter(slug=resolved).first()
        super().save(*args, **kwargs)

    @staticmethod
    def _extract_mobile_whatsapp(raw: str) -> str | None:
        """Normaliza un celular argentino (11/15/54911) a formato wa.me (54911XXXXXXXX)."""
        if not raw:
            return None
        import re

        for part in re.split(r"[/,;]", raw):
            digits = "".join(ch for ch in part if ch.isdigit())
            if len(digits) == 13 and digits.startswith("54911"):
                return digits
            if len(digits) == 12 and digits.startswith("5411"):
                return f"549{digits[2:]}"
            if len(digits) == 11 and digits.startswith("011"):
                # 011 + 8 dígitos es fijo en AMBA salvo que sea celular; evitamos falsos positivos
                continue
            if len(digits) == 10 and digits.startswith("11"):
                return f"549{digits}"
            if len(digits) == 10 and digits.startswith("15"):
                return f"54911{digits[2:]}"
        return None

    @property
    def whatsapp_url(self):
        """Builds a formatted WhatsApp click-to-chat URL (uses whatsapp or mobile phone fallback)."""
        clean_num = None
        if self.whatsapp:
            digits = "".join(filter(str.isdigit, self.whatsapp))
            if len(digits) == 10 and digits.startswith("11"):
                clean_num = f"549{digits}"
            elif len(digits) == 10 and digits.startswith("15"):
                clean_num = f"54911{digits[2:]}"
            elif digits:
                clean_num = digits
        if not clean_num and self.phone:
            clean_num = self._extract_mobile_whatsapp(self.phone)
        if not clean_num:
            return None
        msg = f"¡Hola {self.name}! Te escribo desde el directorio de Hurlingham.xyz."
        import urllib.parse

        encoded_msg = urllib.parse.quote(msg)
        return f"https://wa.me/{clean_num}?text={encoded_msg}"

    @property
    def has_official_subsite(self) -> bool:
        return bool(self.subsite_url and ".hurlingham.xyz" in self.subsite_url.lower())

    @property
    def tracked_whatsapp_url(self):
        if not self.whatsapp_url:
            return None
        from django.urls import reverse

        return reverse("business_outbound", kwargs={"slug": self.slug, "channel": "whatsapp"})

    @property
    def tracked_website_url(self):
        if not (self.subsite_url or self.website_url):
            return None
        from django.urls import reverse

        return reverse("business_outbound", kwargs={"slug": self.slug, "channel": "website"})

    @property
    def tracked_instagram_url(self):
        if not self.instagram:
            return None
        from django.urls import reverse

        return reverse("business_outbound", kwargs={"slug": self.slug, "channel": "instagram"})

    @property
    def phone_ping_url(self):
        if not self.phone_tel_url:
            return None
        from django.urls import reverse

        return reverse("directory:click_ping", kwargs={"slug": self.slug, "channel": "phone"})

    @property
    def phone_tel_url(self):
        """Builds a clickable tel: URI from the first phone number."""
        if not self.phone:
            return None
        import re

        first = re.split(r"[/,;]", self.phone)[0].strip()
        digits = "".join(ch for ch in first if ch.isdigit())
        if not digits:
            return None
        if len(digits) == 8:
            return f"tel:+5411{digits}"
        if len(digits) == 11 and digits.startswith("011"):
            return f"tel:+54{digits[1:]}"
        if len(digits) == 10 and digits.startswith("11"):
            return f"tel:+549{digits}"
        return f"tel:{digits}"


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


class PharmacyDuty(models.Model):
    """Registro diario de farmacias de turno en Partido de Hurlingham (fuente oficial Colfarma Morón)."""

    duty_date = models.DateField("Fecha de turno", db_index=True)
    business = models.ForeignKey(
        Business,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pharmacy_duties",
        verbose_name="Farmacia vinculada",
    )
    zone = models.ForeignKey(
        Zone,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pharmacy_duties",
        verbose_name="Localidad",
    )
    raw_name = models.CharField("Nombre (Colfarma)", max_length=160)
    raw_address = models.CharField("Dirección (Colfarma)", max_length=220, blank=True)
    raw_phone = models.CharField("Teléfono", max_length=80, blank=True)
    raw_whatsapp = models.CharField("WhatsApp", max_length=40, blank=True)
    source_url = models.URLField(
        "Fuente oficial",
        default="https://www.colfarmamoron.org.ar/FarmaciaSearch.aspx?a=2&l=0&t=1",
    )
    synced_at = models.DateTimeField("Última sincronización", auto_now=True)

    class Meta:
        verbose_name = "Farmacia de Turno"
        verbose_name_plural = "Farmacias de Turno"
        ordering = ["-duty_date", "zone__name", "raw_name"]
        constraints = [
            models.UniqueConstraint(fields=["duty_date", "raw_name"], name="unique_pharmacy_duty_per_day"),
        ]

    def __str__(self):
        label = self.business.name if self.business else self.raw_name
        return f"{self.duty_date} · {label}"

    @property
    def display_name(self) -> str:
        return self.business.name if self.business else f"Farmacia {self.raw_name.title()}"

    @property
    def display_address(self) -> str:
        if self.business and self.business.address:
            return self.business.address
        return self.raw_address

    @property
    def display_phone(self) -> str:
        if self.business and self.business.phone:
            return self.business.phone
        return self.raw_phone

    @property
    def display_zone(self):
        return (self.business.zone if self.business and self.business.zone else self.zone)

    @property
    def whatsapp_url(self) -> str | None:
        if self.business and self.business.whatsapp_url:
            return self.business.whatsapp_url
        clean = Business._extract_mobile_whatsapp(self.raw_whatsapp or self.raw_phone)
        if not clean:
            return None
        import urllib.parse

        msg = f"¡Hola {self.display_name}! Te consulto por el turno de hoy desde Hurlingham.xyz."
        return f"https://wa.me/{clean}?text={urllib.parse.quote(msg)}"

    @property
    def phone_tel_url(self) -> str | None:
        if self.business and self.business.phone_tel_url:
            return self.business.phone_tel_url
        raw = self.raw_phone
        if not raw:
            return None
        import re

        first = re.split(r"[/,;]", raw)[0].strip()
        digits = "".join(ch for ch in first if ch.isdigit())
        if not digits:
            return None
        if len(digits) == 8:
            return f"tel:+5411{digits}"
        if len(digits) == 11 and digits.startswith("011"):
            return f"tel:+54{digits[1:]}"
        if len(digits) == 10 and digits.startswith("11"):
            return f"tel:+549{digits}"
        return f"tel:{digits}"


class BusinessClickMetric(models.Model):
    """Métricas mensuales agregadas de clics salientes por comercio (sin tracking personal ni IPs)."""

    CHANNEL_CHOICES = [
        ("whatsapp", "💬 WhatsApp"),
        ("phone", "📞 Teléfono"),
        ("website", "🌐 Sitio web / Subsitio"),
        ("instagram", "📸 Instagram"),
    ]

    business = models.ForeignKey(
        Business,
        on_delete=models.CASCADE,
        related_name="click_metrics",
        verbose_name="Comercio",
    )
    channel = models.CharField("Canal", max_length=16, choices=CHANNEL_CHOICES)
    month = models.DateField("Mes", db_index=True, help_text="Primer día del mes (YYYY-MM-01)")
    clicks = models.PositiveIntegerField("Clics", default=0)
    updated_at = models.DateTimeField("Última actualización", auto_now=True)

    class Meta:
        verbose_name = "Métrica mensual de clics"
        verbose_name_plural = "Métricas mensuales de clics (B2B)"
        ordering = ["-month", "-clicks", "business__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["business", "channel", "month"],
                name="unique_business_click_metric_per_month",
            ),
        ]

    def __str__(self):
        return f"{self.month:%Y-%m} · {self.business.name} · {self.channel}: {self.clicks}"
