from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('pro1', '0004_commerce_system'),
    ]

    operations = [
        migrations.AlterField(
            model_name='fruits',
            name='image',
            field=models.ImageField(blank=True, null=True, upload_to='products/'),
        ),
    ]
