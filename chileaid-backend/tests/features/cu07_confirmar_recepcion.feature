# language: es
Característica: Confirmar recepción de aporte (CU-07)

  Escenario: TC-CU07-01 Confirmación exitosa
    Dado una donación pendiente de 3 unidades con código "CA-TC01-0001" para mi centro
    Cuando confirmo la recepción con el código "CA-TC01-0001"
    Entonces la donación queda "recibido" y la necesidad suma 3 unidades recibidas

  Escenario: TC-CU07-02 Código inválido o de otro centro
    Dado una donación pendiente "CA-TC02B-0001" en el centro de otra organización
    Cuando confirmo la recepción con el código "CA-00000000"
    Entonces el sistema rechaza la confirmación con estado 404
    Cuando confirmo la recepción con el código "CA-TC02B-0001"
    Entonces el sistema rechaza la confirmación con estado 403
    Y la donación del otro centro no se modifica

  Escenario: TC-CU07-03 Segunda confirmación
    Dado una donación pendiente de 3 unidades con código "CA-TC03-0001" para mi centro
    Y la donación "CA-TC03-0001" ya fue confirmada
    Cuando confirmo la recepción con el código "CA-TC03-0001"
    Entonces el sistema rechaza la confirmación con estado 409
    Y la necesidad no suma la cantidad recibida dos veces
