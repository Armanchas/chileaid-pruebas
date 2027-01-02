# language: es
Característica: Visualizar métricas globales de la plataforma
  Como administrador del sistema
  Quiero ver las estadísticas clave y la actividad reciente de las organizaciones
  Para monitorear el estado de la plataforma

  Escenario: TC-CU13-01 Panel con métricas y actividad reciente
    Dado un administrador con sesión iniciada
    Y una plataforma con una organización activa, una pendiente y un centro operativo
    Y un aporte vigente, un aporte cancelado y un lote de distribución
    Y una organización registrada ayer y otra aprobada hoy
    Cuando el administrador consulta el panel principal
    Entonces el panel muestra las métricas:
      | metrica                  | valor |
      | organizacionesActivas    | 1     |
      | organizacionesPendientes | 1     |
      | donacionesTotales        | 1     |
      | donacionesUltimos7Dias   | 1     |
      | emergenciasActivas       | 1     |
      | centrosOperativos        | 1     |
      | entregasRealizadas       | 1     |
    Y el feed de actividad muestra primero "org_aprobada" y después "org_registrada"

  Esquema del escenario: TC-CU13-02 Usuario sin rol de administrador
    Dado un usuario con sesión iniciada como "<rol>"
    Cuando intenta consultar el panel principal
    Entonces el sistema le niega el acceso

    Ejemplos:
      | rol   |
      | donor |
      | org   |

  Escenario: TC-CU13-03 Plataforma sin actividad
    Dado un administrador con sesión iniciada
    Cuando el administrador consulta el panel principal
    Entonces todas las métricas están en cero
    Y el feed de actividad está vacío
    Cuando una organización nueva se registra
    Y el administrador consulta el panel principal
    Entonces el feed de actividad muestra un solo evento "org_registrada"
    Y el panel muestra 1 organización pendiente
