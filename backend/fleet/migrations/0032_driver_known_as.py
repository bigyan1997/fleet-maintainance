from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('fleet', '0031_incident_fault_other_party'),
    ]

    operations = [
        migrations.AddField(
            model_name='driver',
            name='known_as',
            field=models.CharField(blank=True, default='', max_length=60),
        ),
    ]
