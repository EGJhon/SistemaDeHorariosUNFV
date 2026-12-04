from rest_framework import viewsets, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.authtoken.models import Token
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.db import transaction
from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiTypes

from .models import (
    PerfilUsuario,
    Periodo_Academico,
    asignatura,
    docente,
    aula,
    grupo,
    bloque_horario,
    estudiante,
    seleccion,
)
from .serializers import (
    LoginSerializer,
    PerfilUsuarioSerializer,
    PeriodoAcademicoSerializer,
    AsignaturaSerializer,
    DocenteSerializer,
    AulaSerializer,
    GrupoSerializer,
    BloqueHorarioCreateSerializer,
    BloqueHorarioSerializer,
    BloqueHorarioUpdateSerializer,
    AsignarDocenteSerializer,
    SeleccionCreateSerializer,
    SeleccionSerializer,
    EstudianteSerializer,
    HistorialAcademicoSerializer,
    UsuarioListSerializer,
    UsuarioCreateSerializer,
    UsuarioUpdateSerializer,
)
from .services import (
    crear_seleccion,
    anular_seleccion,
    crear_bloque_horario,
    modificar_bloque_horario,
    eliminar_bloque_horario,
    asignar_docente_bloque,
    obtener_horario_general,
    obtener_historial_estudiante,
    obtener_estado_malla_estudiante,
    obtener_oferta_habilitada_estudiante,
    importar_horarios_csv,
)


class LoginView(APIView):
    """
    Endpoint para autenticación de usuarios y obtención de rol (ADMIN, DOCENTE, ESTUDIANTE).
    """
    @extend_schema(
        request=LoginSerializer,
        responses={200: OpenApiTypes.OBJECT, 400: OpenApiTypes.OBJECT},
        summary="Iniciar sesión de usuario",
        description="Autentica las credenciales y devuelve el perfil del usuario (ADMIN, DOCENTE, ESTUDIANTE) junto con los IDs vinculados."
    )
    def post(self, request, *args, **kwargs):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        username = serializer.validated_data['username']
        password = serializer.validated_data['password']

        user = authenticate(username=username, password=password)
        if not user:
            return Response(
                {"error": "Credenciales inválidas. Compruebe el usuario y la contraseña."},
                status=status.HTTP_400_BAD_REQUEST
            )

        perfil, _ = PerfilUsuario.objects.get_or_create(
            user=user,
            defaults={'rol': 'ADMIN' if user.is_superuser else 'ESTUDIANTE'}
        )

        docente_id = getattr(getattr(user, 'docente_profile', None), 'id', None)
        estudiante_id = getattr(getattr(user, 'estudiante_profile', None), 'id', None)

        token, _ = Token.objects.get_or_create(user=user)

        return Response({
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "nombres": user.get_full_name() or user.username,
            "rol": perfil.rol,
            "rol_display": perfil.get_rol_display(),
            "token": token.key,
            "docente_id": docente_id,
            "estudiante_id": estudiante_id,
        }, status=status.HTTP_200_OK)


class SeleccionViewSet(viewsets.ModelViewSet):
    """
    ViewSet para la gestión de selecciones individuales de horarios.
    `POST /api/selecciones/` evalúa de forma secuencial las 5 reglas de negocio de matrícula.
    `POST /api/selecciones/{id}/anular/` anula una selección previamente realizada.
    """
    queryset = seleccion.objects.all().select_related('id_estudiante', 'id_grupo', 'id_periodo', 'id_asignatura')
    serializer_class = SeleccionSerializer

    @extend_schema(
        request=SeleccionCreateSerializer,
        responses={201: SeleccionSerializer, 400: OpenApiTypes.OBJECT},
        summary="Crear selección de horario (estudiante)",
        description="Aplica de forma secuencial las validaciones: Unicidad (1), Cruce (2), Cupo (3), Prerrequisitos (4) y Límite de Créditos (5)."
    )
    def create(self, request, *args, **kwargs):
        serializer = SeleccionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        estudiante_id = serializer.validated_data['id_estudiante']
        grupo_id = serializer.validated_data['id_grupo']

        nueva_seleccion = crear_seleccion(estudiante_id=estudiante_id, grupo_id=grupo_id)
        output_serializer = SeleccionSerializer(nueva_seleccion)
        return Response(output_serializer.data, status=status.HTTP_201_CREATED)

    @extend_schema(
        request=None,
        responses={200: SeleccionSerializer, 400: OpenApiTypes.OBJECT},
        summary="Anular selección de horario",
        description="Anula una selección activa y decremente el cupo ocupado del grupo asociado de forma atómica e idempotente."
    )
    @action(detail=True, methods=['post'], url_path='anular')
    def anular(self, request, pk=None):
        sel_anulada = anular_seleccion(seleccion_id=pk)
        output_serializer = SeleccionSerializer(sel_anulada)
        return Response(output_serializer.data, status=status.HTTP_200_OK)


class BloqueHorarioViewSet(viewsets.ModelViewSet):
    """
    ViewSet para bloques de horario general.
    `POST /api/bloques-horario/` (Regla 6: Consejo de Facultad crea bloques sin docente).
    `PATCH /api/bloques-horario/{id}/asignar-docente/` (Regla 7: Asignación por docente con select_for_update).
    """
    queryset = bloque_horario.objects.all().select_related('id_grupo', 'id_aula', 'id_docente')
    serializer_class = BloqueHorarioSerializer

    def get_serializer_class(self):
        if self.action == 'create':
            return BloqueHorarioCreateSerializer
        if self.action in ['update', 'partial_update']:
            return BloqueHorarioUpdateSerializer
        if self.action == 'asignar_docente':
            return AsignarDocenteSerializer
        return BloqueHorarioSerializer

    @extend_schema(
        request=BloqueHorarioCreateSerializer,
        responses={201: BloqueHorarioSerializer, 400: OpenApiTypes.OBJECT},
        summary="Crear bloque de horario general (sin docente)",
        description="Regla 6: El Consejo de Facultad crea un bloque en aula. Valida traslapes en el aula y disponibilidad declarada."
    )
    def create(self, request, *args, **kwargs):
        serializer = BloqueHorarioCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        bloque = crear_bloque_horario(
            grupo_id=serializer.validated_data['id_grupo'].id,
            dia_semana=serializer.validated_data['dia_semana'],
            hora_inicio=serializer.validated_data['hora_inicio'],
            hora_fin=serializer.validated_data['hora_fin'],
            aula_id=serializer.validated_data['id_aula'].id,
            malla=serializer.validated_data.get('malla')
        )
        output_serializer = BloqueHorarioSerializer(bloque)
        return Response(output_serializer.data, status=status.HTTP_201_CREATED)

    @extend_schema(
        request=BloqueHorarioUpdateSerializer,
        responses={200: BloqueHorarioSerializer, 400: OpenApiTypes.OBJECT},
        summary="Modificar bloque de horario (Consejo de Facultad / Admin)",
        description="Permite modificar día, horario, aula y/o docente con validación de traslapes en aula y carga docente."
    )
    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        serializer = BloqueHorarioUpdateSerializer(data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)

        bloque_actualizado = modificar_bloque_horario(
            bloque_id=kwargs.get('pk'),
            dia_semana=serializer.validated_data.get('dia_semana'),
            hora_inicio=serializer.validated_data.get('hora_inicio'),
            hora_fin=serializer.validated_data.get('hora_fin'),
            aula_id=serializer.validated_data.get('id_aula'),
            docente_id=serializer.validated_data.get('id_docente'),
            desasignar_docente=serializer.validated_data.get('desasignar_docente', False),
        )
        output_serializer = BloqueHorarioSerializer(bloque_actualizado)
        return Response(output_serializer.data, status=status.HTTP_200_OK)

    def partial_update(self, request, *args, **kwargs):
        kwargs['partial'] = True
        return self.update(request, *args, **kwargs)

    @extend_schema(
        summary="Eliminar bloque de horario",
        description="Elimina un bloque de horario existente de forma atómica."
    )
    def destroy(self, request, *args, **kwargs):
        eliminar_bloque_horario(bloque_id=kwargs.get('pk'))
        return Response({"message": "Bloque horario eliminado exitosamente."}, status=status.HTTP_200_OK)

    @extend_schema(
        request=AsignarDocenteSerializer,
        responses={200: BloqueHorarioSerializer, 400: OpenApiTypes.OBJECT},
        summary="Asignar docente a un bloque de horario",
        description="Regla 7: Asigna un docente a un bloque sin docente. Usa select_for_update() y valida id_docente is None y traslapes."
    )
    @action(detail=True, methods=['patch'], url_path='asignar-docente')
    def asignar_docente(self, request, pk=None):
        serializer = AsignarDocenteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        docente_id = serializer.validated_data['id_docente']
        bloque_actualizado = asignar_docente_bloque(bloque_id=pk, docente_id=docente_id)

        output_serializer = BloqueHorarioSerializer(bloque_actualizado)
        return Response(output_serializer.data, status=status.HTTP_200_OK)


class HorarioGeneralView(APIView):
    """
    Regla 8: Consulta del horario general.
    `GET /api/horario-general/?periodo=&ciclo=`
    """
    @extend_schema(
        parameters=[
            OpenApiParameter(name='periodo', description='ID del Periodo Académico', required=True, type=OpenApiTypes.INT),
            OpenApiParameter(name='ciclo', description='Ciclo de la asignatura (ej. II, IV, VI, VIII, X)', required=False, type=OpenApiTypes.STR),
            OpenApiParameter(name='malla', description='Malla curricular (ej. 2021)', required=False, type=OpenApiTypes.STR),
        ],
        responses={200: OpenApiTypes.OBJECT},
        summary="Consultar horario general agrupado",
        description="Regla 8: Devuelve la oferta de horarios agrupada por asignatura y grupo, equivalente a la tabla en el PDF oficial."
    )
    def get(self, request, *args, **kwargs):
        periodo_id = request.query_params.get('periodo')
        ciclo = request.query_params.get('ciclo')
        malla = request.query_params.get('malla')

        if not periodo_id:
            return Response(
                {"error": "El parámetro 'periodo' es obligatorio."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            periodo_id = int(periodo_id)
        except ValueError:
            return Response(
                {"error": "El parámetro 'periodo' debe ser un número entero válido."},
                status=status.HTTP_400_BAD_REQUEST
            )

        horario_agrupado = obtener_horario_general(periodo_id=periodo_id, ciclo=ciclo, malla=malla)
        return Response(horario_agrupado, status=status.HTTP_200_OK)


class ImportarHorariosCSVView(APIView):
    """
    Endpoint para carga masiva de horarios desde archivo CSV o texto plano.
    POST /api/horario-general/importar-csv/
    Parámetros (FormData o JSON):
    - periodo_id: int
    - archivo: Archivo CSV subido
    - contenido_csv: String con el CSV (alternativa al archivo)
    - solo_validar: bool (default False)
    """
    @extend_schema(
        summary="Importación masiva de horarios vía CSV",
        description="Permite a los administradores subir un archivo CSV con horarios (sin docentes asignados) y crearlos masivamente en el periodo."
    )
    def post(self, request, *args, **kwargs):
        periodo_id = request.data.get('periodo_id') or request.data.get('periodo')
        if not periodo_id:
            return Response({"error": "El campo 'periodo_id' es obligatorio."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            periodo_id = int(periodo_id)
        except ValueError:
            return Response({"error": "El 'periodo_id' debe ser un número entero válido."}, status=status.HTTP_400_BAD_REQUEST)

        archivo = request.FILES.get('archivo')
        contenido_csv = request.data.get('contenido_csv')

        if not archivo and not contenido_csv:
            return Response(
                {"error": "Debe proporcionar un archivo CSV ('archivo') o texto CSV ('contenido_csv')."},
                status=status.HTTP_400_BAD_REQUEST
            )

        data_source = archivo if archivo else contenido_csv
        solo_validar = str(request.data.get('solo_validar', 'false')).lower() in ('true', '1')
        crear_aulas = str(request.data.get('crear_aulas', 'true')).lower() in ('true', '1')

        resultado = importar_horarios_csv(
            contenido_o_archivo=data_source,
            periodo_id=periodo_id,
            crear_aulas=crear_aulas,
            solo_validar=solo_validar,
        )

        status_code = status.HTTP_200_OK if resultado["exito"] else (
            status.HTTP_207_MULTI_STATUS if resultado.get("bloques_creados", 0) > 0 else status.HTTP_400_BAD_REQUEST
        )
        return Response(resultado, status=status_code)



# Additional ViewSets for simple admin / lookup
class PeriodoAcademicoViewSet(viewsets.ModelViewSet):
    queryset = Periodo_Academico.objects.all().order_by('-fecha_inicio', '-id')
    serializer_class = PeriodoAcademicoSerializer


class AsignaturaViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = asignatura.objects.all()
    serializer_class = AsignaturaSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        malla = self.request.query_params.get('malla')
        if malla:
            qs = qs.filter(malla=malla)
        return qs

    @extend_schema(
        summary="Listar planes de estudio (mallas) disponibles",
        description="Retorna la lista de mallas curriculares registradas en las asignaturas.",
    )
    @action(detail=False, methods=['get'], url_path='mallas')
    def mallas(self, request):
        mallas = (
            asignatura.objects.values_list('malla', flat=True)
            .distinct()
            .order_by('malla')
        )
        return Response(list(mallas), status=status.HTTP_200_OK)


class DocenteViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = docente.objects.all().prefetch_related('bloques')
    serializer_class = DocenteSerializer

    @extend_schema(
        parameters=[
            OpenApiParameter(name='periodo', description='ID del Periodo Académico', required=False, type=OpenApiTypes.INT),
        ],
        summary="Carga lectiva y horas de dictado del docente",
        description="Retorna el desglose de horas académicas y bloques asignados al docente."
    )
    @action(detail=True, methods=['get'], url_path='carga-lectiva')
    def carga_lectiva(self, request, pk=None):
        doc = self.get_object()
        periodo_id = request.query_params.get('periodo')
        bloques = doc.bloques.all().select_related('id_grupo', 'id_grupo__codigo', 'id_aula')
        if periodo_id:
            bloques = bloques.filter(id_grupo__id_periodo_id=periodo_id)

        total_minutos = sum(
            (b.hora_fin.hour * 60 + b.hora_fin.minute) - (b.hora_inicio.hour * 60 + b.hora_inicio.minute)
            for b in bloques
        )
        horas_pedagogicas = round(total_minutos / 50)
        horas_cronologicas = round(total_minutos / 60, 1)

        return Response({
            "docente_id": doc.id,
            "docente_nombre": doc.nombre,
            "total_bloques": bloques.count(),
            "total_horas_pedagogicas": horas_pedagogicas,
            "total_horas_cronologicas": horas_cronologicas,
            "total_minutos": total_minutos,
        }, status=status.HTTP_200_OK)


class AulaViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = aula.objects.all()
    serializer_class = AulaSerializer


class GrupoViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = grupo.objects.all()
    serializer_class = GrupoSerializer


class EstudianteViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = estudiante.objects.all()
    serializer_class = EstudianteSerializer

    @extend_schema(
        summary="Historial académico de notas del estudiante",
        description="Retorna el listado de asignaturas cursadas, notas obtenidas y estado de aprobación."
    )
    @action(detail=True, methods=['get'], url_path='historial')
    def historial(self, request, pk=None):
        registros = obtener_historial_estudiante(estudiante_id=pk)
        serializer = HistorialAcademicoSerializer(registros, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Malla curricular y dependencias para el estudiante",
        description="Retorna la malla curricular completa con dependencias y el estado actual del estudiante (aprobado, habilitado, bloqueado, matriculado)."
    )
    @action(detail=True, methods=['get'], url_path='malla-curricular')
    def malla_curricular(self, request, pk=None):
        malla = obtener_estado_malla_estudiante(estudiante_id=pk)
        return Response(malla, status=status.HTTP_200_OK)

    @extend_schema(
        parameters=[
            OpenApiParameter(name='periodo', description='ID del Periodo Académico', required=True, type=OpenApiTypes.INT),
        ],
        summary="Oferta horaria filtrada por prerrequisitos cumplidos",
        description="Retorna la oferta horaria del periodo evaluando para cada grupo si el estudiante cumple los prerrequisitos requeridos."
    )
    @action(detail=True, methods=['get'], url_path='oferta-habilitada')
    def oferta_habilitada(self, request, pk=None):
        periodo_id = request.query_params.get('periodo')
        if not periodo_id:
            return Response({"error": "El parámetro 'periodo' es obligatorio."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            periodo_id = int(periodo_id)
        except ValueError:
            return Response({"error": "El parámetro 'periodo' debe ser un número entero."}, status=status.HTTP_400_BAD_REQUEST)

        oferta = obtener_oferta_habilitada_estudiante(estudiante_id=pk, periodo_id=periodo_id)
        return Response(oferta, status=status.HTTP_200_OK)


class UsuarioViewSet(viewsets.ModelViewSet):
    """
    ViewSet para la gestión administrativa de usuarios (ADMINISTRADOR, DOCENTE, ESTUDIANTE).
    """
    queryset = User.objects.all().select_related('perfil', 'docente_profile', 'estudiante_profile').order_by('-id')
    serializer_class = UsuarioListSerializer

    @extend_schema(
        request=UsuarioCreateSerializer,
        responses={201: UsuarioListSerializer, 400: OpenApiTypes.OBJECT},
        summary="Crear usuario con perfil y rol",
        description="Crea un nuevo usuario de Django y le asigna su perfil (ADMIN, DOCENTE, ESTUDIANTE) junto con las entidades asociadas."
    )
    def create(self, request, *args, **kwargs):
        serializer = UsuarioCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        username = serializer.validated_data['username']
        password = serializer.validated_data['password']
        email = serializer.validated_data.get('email', '')
        first_name = serializer.validated_data.get('first_name', '')
        last_name = serializer.validated_data.get('last_name', '')
        rol = serializer.validated_data.get('rol', 'ESTUDIANTE')
        codigo_uni = serializer.validated_data.get('codigo_universitario', '') or username
        ciclo = serializer.validated_data.get('ciclo_actual', 'I')
        malla = serializer.validated_data.get('malla', '2021') or '2021'

        if User.objects.filter(username=username).exists():
            return Response(
                {"error": f"El nombre de usuario '{username}' ya está registrado."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Crear Usuario de Django
        user = User.objects.create_user(
            username=username,
            password=password,
            email=email,
            first_name=first_name,
            last_name=last_name,
            is_staff=(rol == 'ADMIN'),
            is_superuser=(rol == 'ADMIN')
        )

        # Crear PerfilUsuario
        PerfilUsuario.objects.get_or_create(user=user, defaults={'rol': rol})

        # Nombre completo
        nombres_completos = user.get_full_name() or f"{first_name} {last_name}".strip() or username

        # Crear Perfil específico según Rol
        if rol == 'ESTUDIANTE':
            estudiante.objects.get_or_create(
                codigo_universitario=codigo_uni,
                defaults={
                    'nombres': nombres_completos,
                    'ciclo_actual': ciclo,
                    'malla': malla,
                    'usuario': user
                }
            )
        elif rol == 'DOCENTE':
            docente.objects.get_or_create(
                email=email or f"{username}@unfv.edu.pe",
                defaults={
                    'nombre': nombres_completos,
                    'usuario': user
                }
            )

        output_serializer = UsuarioListSerializer(user)
        return Response(output_serializer.data, status=status.HTTP_201_CREATED)

    @extend_schema(
        request=UsuarioUpdateSerializer,
        responses={200: UsuarioListSerializer, 400: OpenApiTypes.OBJECT},
        summary="Editar usuario, rol y perfil asociado",
        description=(
            "Actualiza los datos de un usuario existente. Si cambia el rol, sincroniza su "
            "PerfilUsuario y crea/actualiza/desvincula el perfil de estudiante o docente."
        ),
    )
    def update(self, request, *args, **kwargs):
        user = self.get_object()
        serializer = UsuarioUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        username = (data.get('username') or user.username).strip()
        if not username:
            return Response(
                {"error": "El nombre de usuario no puede estar vacío."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if User.objects.filter(username=username).exclude(pk=user.pk).exists():
            return Response(
                {"error": f"El nombre de usuario '{username}' ya está registrado."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        email = data.get('email', user.email) or ''
        first_name = data.get('first_name', user.first_name) or ''
        last_name = data.get('last_name', user.last_name) or ''
        rol_final = data.get('rol') or getattr(getattr(user, 'perfil', None), 'rol', None) or (
            'ADMIN' if user.is_superuser else 'ESTUDIANTE'
        )
        codigo_uni = (data.get('codigo_universitario') or '').strip() or username
        ciclo = data.get('ciclo_actual') or 'I'
        malla = data.get('malla') or '2021'
        nombres_completos = f"{first_name} {last_name}".strip() or username

        # Validaciones previas (fuera de la transacción para no guardar cambios parciales)
        est = estudiante.objects.filter(usuario=user).first()
        if rol_final == 'ESTUDIANTE':
            if est is None:
                est = estudiante.objects.filter(
                    codigo_universitario=codigo_uni, usuario__isnull=True
                ).first()
            conflicto = estudiante.objects.filter(codigo_universitario=codigo_uni)
            if est is not None:
                conflicto = conflicto.exclude(pk=est.pk)
            if conflicto.exists():
                return Response(
                    {
                        "error": (
                            f"El código universitario '{codigo_uni}' ya está asignado "
                            "a otro estudiante."
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

        doc = docente.objects.filter(usuario=user).first()
        doc_email = email or f"{username}@unfv.edu.pe"
        if rol_final == 'DOCENTE':
            conflicto = docente.objects.filter(email=doc_email).exclude(usuario=user)
            if doc is not None:
                conflicto = conflicto.exclude(pk=doc.pk)
            if conflicto.exists():
                return Response(
                    {
                        "error": (
                            f"El correo '{doc_email}' ya está asignado a otro docente."
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if doc is None:
                # Reutiliza un docente sin usuario con ese correo
                doc = docente.objects.filter(
                    email=doc_email, usuario__isnull=True
                ).first()

        with transaction.atomic():
            user.username = username
            user.email = email
            user.first_name = first_name
            user.last_name = last_name
            user.is_staff = rol_final == 'ADMIN'
            user.is_superuser = rol_final == 'ADMIN'
            password = data.get('password')
            if password:
                user.set_password(password)
            user.save()

            # Perfil genérico con el rol
            perfil, _ = PerfilUsuario.objects.get_or_create(
                user=user, defaults={'rol': rol_final}
            )
            if perfil.rol != rol_final:
                perfil.rol = rol_final
                perfil.save(update_fields=['rol'])

            # Perfil de estudiante
            if rol_final == 'ESTUDIANTE':
                if est is None:
                    est = estudiante(usuario=user)
                est.codigo_universitario = codigo_uni
                est.nombres = nombres_completos
                est.ciclo_actual = ciclo
                est.malla = malla
                est.usuario = user
                est.save()
            elif est is not None:
                est.usuario = None
                est.save(update_fields=['usuario'])

            # Perfil de docente
            if rol_final == 'DOCENTE':
                if doc is None:
                    doc = docente(usuario=user)
                doc.nombre = nombres_completos
                doc.email = doc_email
                doc.usuario = user
                doc.save()
            elif doc is not None:
                doc.usuario = None
                doc.save(update_fields=['usuario'])

        output_serializer = UsuarioListSerializer(user)
        return Response(output_serializer.data, status=status.HTTP_200_OK)


