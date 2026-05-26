from io import BytesIO

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand

from pro1.models import Fruits


SAMPLE = [
    ('Strawberries 250g', 89, 'fruits', 'Fresh hand-picked strawberries.'),
    ('Avocado (2 pcs)', 120, 'fruits', 'Creamy Hass avocados.'),
    ('Kiwi Gold (4 pcs)', 179, 'fruits', 'Sweet golden kiwis.'),
    ('Tomato 1kg', 40, 'vegetables', 'Farm fresh tomatoes.'),
    ('Carrot 500g', 60, 'vegetables', 'Organic carrots.'),
    ('Broccoli 500g', 49, 'vegetables', 'Crisp broccoli florets.'),
    ('Organic Milk 1L', 69, 'dairy', 'A2 pasteurised milk.'),
    ('Cheddar Cheese 200g', 219, 'dairy', 'Aged cheddar cheese.'),
    ('Dark Chocolate 70%', 149, 'snacks', 'Belgian dark chocolate.'),
    ('Popcorn Butter 150g', 59, 'snacks', 'Butter flavoured popcorn.'),
    ('Orange Juice 1L', 99, 'juices', 'No added sugar.'),
    ('Chicken Breast 500g', 199, 'meatfish', 'Fresh chilled chicken.'),
    ('Organic Honey 250g', 299, 'organic', 'Pure organic honey.'),
]


class Command(BaseCommand):
    help = 'Add sample grocery products to database'

    def handle(self, *args, **options):
        try:
            from PIL import Image
        except ImportError:
            Image = None

        created = 0
        for title, price, category, desc in SAMPLE:
            if Fruits.objects.filter(title=title, category=category).exists():
                continue
            fruit = Fruits(title=title, price=price, category=category, description=desc, stock=50)
            if Image:
                img = Image.new('RGB', (300, 300), (46, 125, 50))
                buf = BytesIO()
                img.save(buf, format='JPEG')
                fruit.image.save(f'{title[:20]}.jpg', ContentFile(buf.getvalue()), save=False)
            fruit.save()
            created += 1
        self.stdout.write(self.style.SUCCESS(f'Added {created} products. Total: {Fruits.objects.count()}'))
