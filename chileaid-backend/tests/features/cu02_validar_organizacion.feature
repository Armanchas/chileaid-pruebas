# language: es
Característica: Validar organización receptora
  Escenario: TC-CU02-01 Aprobar una organización pendiente
    Dado un administrador autenticado y una organización pendiente
    Cuando aprueba la organización
    Entonces la organización queda activa y se registra su aprobación

  Escenario: TC-CU02-02 Un donante no puede aprobar organizaciones
    Dado un donante autenticado y una organización pendiente
    Cuando intenta aprobar la organización
    Entonces la aprobación se rechaza por falta de permisos y no cambia la organización

  Escenario: TC-CU02-03 Una organización solo se aprueba una vez
    Dado un administrador autenticado y una organización pendiente
    Y la organización ya fue aprobada
    Cuando intenta aprobar nuevamente la organización
    Entonces la segunda aprobación se rechaza sin duplicar el evento
