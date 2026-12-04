import os
import csv
import datetime
from django.conf import settings
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from horarios.models import (
    PerfilUsuario,
    Periodo_Academico,
    asignatura,
    docente,
    aula,
    grupo,
    bloque_horario,
    estudiante,
    seleccion,
    Prerequisitos,
    HistorialAcademico,
    SolicitudAmpliacion,
)


class Command(BaseCommand):
    help = 'Carga datos semilla oficiales EPIS Plan 2019: 70 asignaturas, prerrequisitos, aulas, horarios y estudiantes.'

    def handle(self, *args, **options):
        self.stdout.write(self.style.WARNING("Iniciando reseteo y carga completa de la Malla 2019 y Horarios EPIS..."))

        # 0. Limpieza previa total de datos dinámicos y asignaturas
        seleccion.objects.all().delete()
        bloque_horario.objects.all().delete()
        grupo.objects.all().delete()
        HistorialAcademico.objects.all().delete()
        Prerequisitos.objects.all().delete()
        asignatura.objects.all().delete()

        # 1. Usuario Administrador
        admin_user, _ = User.objects.get_or_create(
            username="admin",
            defaults={"email": "admin.epis@unfv.edu.pe", "first_name": "Consejo de", "last_name": "Facultad", "is_staff": True, "is_superuser": True}
        )
        admin_user.set_password("admin123")
        admin_user.save()
        PerfilUsuario.objects.get_or_create(user=admin_user, defaults={"rol": "ADMIN"})

        # 2. Periodos Académicos
        periodo_2024_1, _ = Periodo_Academico.objects.get_or_create(
            nombre="2024-1",
            defaults={"fecha_inicio": datetime.date(2024, 3, 15), "fecha_fin": datetime.date(2024, 7, 20)}
        )
        periodo_2024_2, _ = Periodo_Academico.objects.get_or_create(
            nombre="2024-2",
            defaults={"fecha_inicio": datetime.date(2024, 8, 15), "fecha_fin": datetime.date(2024, 12, 20)}
        )
        periodo_2025_1, _ = Periodo_Academico.objects.get_or_create(
            nombre="2025-1",
            defaults={"fecha_inicio": datetime.date(2025, 3, 15), "fecha_fin": datetime.date(2025, 7, 20)}
        )
        periodo_2025_2, _ = Periodo_Academico.objects.get_or_create(
            nombre="2025-2",
            defaults={"fecha_inicio": datetime.date(2025, 8, 15), "fecha_fin": datetime.date(2025, 12, 20)}
        )
        periodo_impar, _ = Periodo_Academico.objects.get_or_create(
            nombre="2026-1",
            defaults={"fecha_inicio": datetime.date(2026, 3, 15), "fecha_fin": datetime.date(2026, 7, 20)}
        )
        periodo_par, _ = Periodo_Academico.objects.get_or_create(
            nombre="2026-2",
            defaults={"fecha_inicio": datetime.date(2026, 8, 15), "fecha_fin": datetime.date(2026, 12, 20)}
        )

        # 3. Aulas
        aulas_codigos = [
            ("A1-1", "Teoría"), ("A2-1", "Teoría"), ("A3-1", "Teoría"), ("A4-1", "Teoría"), ("A5-1", "Teoría"),
            ("A6-1", "Teoría"), ("A7-1", "Teoría"), ("A8-1", "Teoría"), ("A9-1", "Teoría"), ("A10-1", "Teoría"),
            ("LAB-101", "Laboratorio"), ("LAB-102", "Laboratorio"), ("LAB-103", "Laboratorio")
        ]
        aula_objs = {}
        for cod, tipo in aulas_codigos:
            a_obj, _ = aula.objects.get_or_create(codigo=cod, defaults={"tipo": tipo})
            aula_objs[cod] = a_obj

        # 4. Docentes
        docentes_data = [
            {"username": "cmendoza", "nombre": "Ing. Carlos Mendoza", "email": "cmendoza@unfv.edu.pe"},
            {"username": "agutierrez", "nombre": "Dra. Ana Gutiérrez", "email": "agutierrez@unfv.edu.pe"},
            {"username": "rtorres", "nombre": "Mag. Roberto Torres", "email": "rtorres@unfv.edu.pe"},
            {"username": "pvega", "nombre": "Ing. Patricia Vega", "email": "pvega@unfv.edu.pe"},
            {"username": "framos", "nombre": "Dr. Fernando Ramos", "email": "framos@unfv.edu.pe"},
            {"username": "ecastro", "nombre": "Ing. Elena Castro", "email": "ecastro@unfv.edu.pe"},
        ]
        doc_objs = []
        for d in docentes_data:
            u, _ = User.objects.get_or_create(username=d["username"], defaults={"email": d["email"], "first_name": d["nombre"]})
            u.set_password("docente123")
            u.save()
            PerfilUsuario.objects.get_or_create(user=u, defaults={"rol": "DOCENTE"})
            doc_obj, _ = docente.objects.get_or_create(email=d["email"], defaults={"nombre": d["nombre"], "usuario": u})
            doc_obj.usuario = u
            doc_obj.save()
            doc_objs.append(doc_obj)

        # 5. Cargar Malla Curricular 2019 (70 asignaturas)
        malla_csv_path = os.path.join(settings.BASE_DIR, "malla_curricular_epis_2019.csv")
        asig_objs = {}
        prereqs_pending = []

        if os.path.exists(malla_csv_path):
            with open(malla_csv_path, mode="r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    cod = row["codigo_asignatura"].strip()
                    nom = row["asignatura"].strip()
                    ciclo = row["ciclo"].strip()
                    cred = int(row.get("creditos") or 3)
                    bloques = int(row.get("bloques_semanales") or 1)
                    ht = 2 if bloques == 1 else 3
                    hp = max(1, cred - ht + 1)
                    prereq = row.get("prerrequisito", "").strip()

                    obj, _ = asignatura.objects.get_or_create(
                        codigo=cod,
                        defaults={
                            "nombre": nom,
                            "ciclo": ciclo,
                            "creditos": cred,
                            "horas_teoria": ht,
                            "horas_practica": hp,
                            "malla": "2019"
                        }
                    )
                    obj.nombre = nom
                    obj.ciclo = ciclo
                    obj.creditos = cred
                    obj.horas_teoria = ht
                    obj.horas_practica = hp
                    obj.malla = "2019"
                    obj.save()
                    asig_objs[cod] = obj

                    if prereq:
                        for p in prereq.split(","):
                            p_clean = p.strip()
                            if p_clean:
                                prereqs_pending.append((cod, p_clean))
        else:
            self.stdout.write(self.style.ERROR(f"No se encontró el archivo {malla_csv_path}"))
            return

        self.stdout.write(self.style.SUCCESS(f"Se registraron {len(asig_objs)} asignaturas de la Malla 2019."))

        # 6. Registrar Prerrequisitos
        count_prereqs = 0
        for cod, req in prereqs_pending:
            if cod in asig_objs and req in asig_objs:
                Prerequisitos.objects.get_or_create(
                    asignatura_codigo=asig_objs[cod],
                    asignatura_requisito=asig_objs[req]
                )
                count_prereqs += 1
        self.stdout.write(self.style.SUCCESS(f"Se registraron {count_prereqs} reglas de prerrequisitos."))

        # 7. Helper para cargar horarios desde CSV
        def cargar_horarios_desde_csv(csv_filename, target_period, asignar_docentes=False):
            filepath = os.path.join(settings.BASE_DIR, csv_filename)
            if not os.path.exists(filepath):
                self.stdout.write(self.style.WARNING(f"Archivo de horarios no encontrado: {filepath}"))
                return

            bloques_creados = 0
            with open(filepath, mode="r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for idx, row in enumerate(reader):
                    cod_asig = row["codigo_asignatura"].strip()
                    if cod_asig not in asig_objs:
                        continue

                    asig = asig_objs[cod_asig]
                    sec = row.get("seccion", "A").strip()
                    turno = row.get("turno", "Mañana").strip()
                    vac = int(row.get("vacantes") or 30)
                    dia = row.get("dia_semana", "LUNES").strip().upper()
                    
                    h_ini_str = row.get("hora_inicio", "08:00").strip()
                    h_fin_str = row.get("hora_fin", "09:40").strip()
                    h_ini = datetime.time(*[int(x) for x in h_ini_str.split(":")[:2]])
                    h_fin = datetime.time(*[int(x) for x in h_fin_str.split(":")[:2]])

                    aula_cod = row.get("aula", "A1-1").strip()
                    if aula_cod not in aula_objs:
                        tipo_au = "Laboratorio" if "LAB" in aula_cod else "Teoría"
                        aula_objs[aula_cod], _ = aula.objects.get_or_create(codigo=aula_cod, defaults={"tipo": tipo_au})
                    aula_target = aula_objs[aula_cod]

                    # Grupo
                    grp, _ = grupo.objects.get_or_create(
                        codigo=asig,
                        seccion=sec,
                        id_periodo=target_period,
                        defaults={
                            "turno": turno,
                            "vacantes": vac,
                            "cupos_ocupados": 0
                        }
                    )

                    # Asignación de docente (opcional para dar ejemplos al inicio)
                    doc_asignado = None
                    if asignar_docentes:
                        # Asignar a algunos bloques para demostrar cálculo de horas dictando
                        doc_asignado = doc_objs[idx % len(doc_objs)]

                    bloque_horario.objects.get_or_create(
                        id_grupo=grp,
                        dia_semana=dia,
                        hora_inicio=h_ini,
                        hora_fin=h_fin,
                        defaults={
                            "id_aula": aula_target,
                            "id_docente": doc_asignado
                        }
                    )
                    bloques_creados += 1

            self.stdout.write(self.style.SUCCESS(f"Periodo {target_period.nombre}: {bloques_creados} bloques cargados."))

        # Cargar Horarios 2026-1 (Impar) y 2026-2 (Par)
        # Asignamos docentes en el impar y dejamos la mayoría sin docentes en el par para asignación interactiva
        cargar_horarios_desde_csv("horarios_impar_2026_1.csv", periodo_impar, asignar_docentes=True)
        cargar_horarios_desde_csv("horarios_par_2026_2.csv", periodo_par, asignar_docentes=False)

        # Asignar al menos a 2 docentes en 2026-2 para que no esté vacío en el panel docente inicial
        bloques_par_doc = bloque_horario.objects.filter(id_grupo__id_periodo=periodo_par)[:4]
        for i, b in enumerate(bloques_par_doc):
            b.id_docente = doc_objs[i % len(doc_objs)]
            b.save()

        # 8. Estudiantes de Malla 2019
        estudiantes_data = [
            {"codigo": "2021001001", "nombres": "Juan Pérez Gómez", "ciclo": "IV", "malla": "2019"},
            {"codigo": "2022002002", "nombres": "María López Torres", "ciclo": "II", "malla": "2019"},
            {"codigo": "2023003003", "nombres": "Carlos Sánchez Vílchez", "ciclo": "VI", "malla": "2019"},
        ]
        est_dict = {}
        for ed in estudiantes_data:
            u, _ = User.objects.get_or_create(username=ed["codigo"], defaults={"email": f"{ed['codigo']}@unfv.edu.pe", "first_name": ed["nombres"]})
            u.set_password("estudiante123")
            u.save()
            PerfilUsuario.objects.get_or_create(user=u, defaults={"rol": "ESTUDIANTE"})

            e_obj, _ = estudiante.objects.get_or_create(
                codigo_universitario=ed["codigo"],
                defaults={"nombres": ed["nombres"], "ciclo_actual": ed["ciclo"], "malla": ed["malla"], "usuario": u}
            )
            e_obj.usuario = u
            e_obj.ciclo_actual = ed["ciclo"]
            e_obj.malla = ed["malla"]
            e_obj.save()
            est_dict[ed["codigo"]] = e_obj

        # 9. Historial Académico de Notas (Cursos Aprobados en Ciclos Anteriores con Malla 2019)
        self.stdout.write(self.style.NOTICE("Generando historial de notas y cursos aprobados (Malla 2019)..."))

        # Estudiante 1: Juan Pérez Gómez (en Ciclo IV)
        # Ha aprobado Ciclo I (2024-1), Ciclo II (2024-2) y Ciclo III (2025-1)
        juan = est_dict["2021001001"]
        historial_juan = [
            # Ciclo I en 2024-1
            ("SI-101", 16.0, periodo_2024_1), ("SI-102", 15.0, periodo_2024_1), ("SI-103", 17.0, periodo_2024_1),
            ("SI-104", 14.0, periodo_2024_1), ("SI-105", 16.5, periodo_2024_1), ("SI-106", 18.0, periodo_2024_1),
            ("SI-107", 14.5, periodo_2024_1), ("SI-108", 16.0, periodo_2024_1),

            # Ciclo II en 2024-2
            ("SI-201", 15.5, periodo_2024_2), ("SI-202", 16.0, periodo_2024_2), ("SI-203", 15.0, periodo_2024_2),
            ("SI-204", 17.0, periodo_2024_2), ("SI-205", 14.0, periodo_2024_2), ("SI-206", 16.0, periodo_2024_2),
            ("SI-207", 13.5, periodo_2024_2), ("SI-208", 16.5, periodo_2024_2),

            # Ciclo III en 2025-1
            ("SI-301", 16.0, periodo_2025_1), ("SI-302", 15.0, periodo_2025_1), ("SI-303", 14.0, periodo_2025_1),
            ("SI-304", 16.0, periodo_2025_1), ("SI-305", 17.0, periodo_2025_1), ("SI-306", 15.0, periodo_2025_1),
            ("SI-307", 14.5, periodo_2025_1), ("SI-308", 17.5, periodo_2025_1),
        ]
        for cod, nota, per in historial_juan:
            if cod in asig_objs:
                HistorialAcademico.objects.create(
                    nota=nota,
                    estado="aprobado",
                    id_estudiante=juan,
                    id_asignatura=asig_objs[cod],
                    id_periodo=per
                )

        # Estudiante 2: María López Torres (en Ciclo II)
        # Ha aprobado Ciclo I (2025-1)
        maria = est_dict["2022002002"]
        historial_maria = [
            ("SI-101", 17.0, periodo_2025_1), ("SI-102", 18.0, periodo_2025_1), ("SI-103", 16.0, periodo_2025_1),
            ("SI-104", 15.5, periodo_2025_1), ("SI-105", 17.0, periodo_2025_1), ("SI-106", 19.0, periodo_2025_1),
            ("SI-107", 16.0, periodo_2025_1), ("SI-108", 18.5, periodo_2025_1),
        ]
        for cod, nota, per in historial_maria:
            if cod in asig_objs:
                HistorialAcademico.objects.create(
                    nota=nota,
                    estado="aprobado",
                    id_estudiante=maria,
                    id_asignatura=asig_objs[cod],
                    id_periodo=per
                )
        # Ampliación de créditos para María (24 créditos)
        SolicitudAmpliacion.objects.get_or_create(
            id_estudiante=maria,
            id_periodo=periodo_par,
            defaults={"creditosAdicionales": 2, "estado": "aprobada"}
        )

        # Estudiante 3: Carlos Sánchez Vílchez (en Ciclo VI)
        # Ha aprobado Ciclos I al V
        carlos = est_dict["2023003003"]
        ciclos_carlos = ["I", "II", "III", "IV", "V"]
        for asig_k, asig_v in asig_objs.items():
            if asig_v.ciclo in ciclos_carlos:
                HistorialAcademico.objects.create(
                    nota=16.0,
                    estado="aprobado",
                    id_estudiante=carlos,
                    id_asignatura=asig_v,
                    id_periodo=periodo_2025_2
                )

        self.stdout.write(self.style.SUCCESS("=========================================================="))
        self.stdout.write(self.style.SUCCESS("¡Malla Curricular EPIS 2019 (70 cursos) y Horarios Reales cargados con éxito!"))
        self.stdout.write(self.style.SUCCESS("=========================================================="))
