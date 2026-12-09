from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('fleet', '0032_driver_known_as'),
    ]

    operations = [
        migrations.AddField(
            model_name='incident',
            name='weather',
            field=models.CharField(blank=True, choices=[('Clear / sunny', 'Clear / sunny'), ('Cloudy', 'Cloudy'), ('Light rain', 'Light rain'), ('Heavy rain / storm', 'Heavy rain / storm'), ('Fog', 'Fog'), ('Strong wind', 'Strong wind'), ('Other', 'Other')], default='', max_length=20),
        ),
    ]
