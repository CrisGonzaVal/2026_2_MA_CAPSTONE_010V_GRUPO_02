import { provideHttpClient, withInterceptors } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';

import { tokenInterceptor } from '../../core/interceptors/token.interceptor';
import { AutenticacionService } from '../../core/services/auth.service';
import { URL_API } from '../../shared/config/url-api';
import { InstitucionAltaControlRespuesta } from '../../shared/interfaces';
import { AltaInstitucionComponent } from './alta-institucion.component';

/**
 * Alta de institución del portal `/control` (Feature 010, AC-7…AC-9/AC-15).
 *
 * Seam bajo prueba: la **interfaz pública del componente** — el formulario, el
 * `POST` real bajo `HttpTestingController` y el DOM. El cliente solo envía el
 * DTO `InstitucionAltaControlCrear` (nunca esquema, versión, rol ni estado) y
 * presenta estados de carga, error real y éxito, sin fingir éxito.
 *
 * El `tokenInterceptor` real es asíncrono (espera el token de Clerk), así que el
 * `POST` se materializa tras un microtask: cada acción de envío espera
 * `whenStable()` antes de interrogar al `HttpTestingController`.
 */
describe('AltaInstitucionComponent', () => {
  const RUTA_ALTA = `${URL_API}/control/instituciones/`;

  /** Cuerpo mínimo y válido del DTO, en `snake_case`. */
  const DATOS_VALIDOS = {
    institucion_id: 'inst-nueva',
    nombre: 'Institución Nueva',
    rut: '76.111.222-8',
    direccion: 'Av. Siempre Viva 742',
    correo_administrador: 'admin@nueva.cl',
    nombre_administrador: 'Ana',
    apellido_administrador: 'Pérez',
    departamento_nombre_administrativo: 'Administración',
  };

  function respuesta(
    sobrescribir: Partial<InstitucionAltaControlRespuesta> = {},
  ): InstitucionAltaControlRespuesta {
    return {
      institucion_id: 'inst-nueva',
      nombre: 'Institución Nueva',
      correo_administrador: 'admin@nueva.cl',
      nombre_esquema: 'tenant_inst_nueva_ab12cd34',
      version_esquema: '010.1',
      estado: 'operativa',
      mensaje: 'Institución aprovisionada correctamente.',
      ...sobrescribir,
    };
  }

  let fixture: ComponentFixture<AltaInstitucionComponent>;
  let httpMock: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [AltaInstitucionComponent],
      providers: [
        provideHttpClient(withInterceptors([tokenInterceptor])),
        provideHttpClientTesting(),
        // El interceptor existente es la única fuente del Bearer de Clerk.
        {
          provide: AutenticacionService,
          useValue: { obtenerToken: () => Promise.resolve('token-control') },
        },
      ],
    }).compileComponents();

    httpMock = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(AltaInstitucionComponent);
    fixture.detectChanges();
  });

  afterEach(() => {
    httpMock.verify({ ignoreCancelled: true });
  });

  function texto(): string {
    return (fixture.nativeElement as HTMLElement).textContent ?? '';
  }

  function botonEnviar(): HTMLButtonElement {
    const boton = (fixture.nativeElement as HTMLElement).querySelector(
      'button[type="submit"]',
    );
    return boton as HTMLButtonElement;
  }

  function completarFormulario(datos: typeof DATOS_VALIDOS = DATOS_VALIDOS): void {
    fixture.componentInstance.formulario.patchValue(datos);
    fixture.detectChanges();
  }

  /** Envía el formulario y espera a que el interceptor asíncrono emita la petición. */
  async function enviar(): Promise<void> {
    botonEnviar().click();
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
  }

  // -------------------------------------------------------------------------
  // Contrato del DTO
  // -------------------------------------------------------------------------

  it('AC-9: envía solo el DTO del alta, sin esquema, versión, rol ni estado', async () => {
    completarFormulario();
    await enviar();

    const peticion = httpMock.expectOne(RUTA_ALTA);
    expect(peticion.request.method).toBe('POST');
    expect(Object.keys(peticion.request.body as object).sort()).toEqual(
      [
        'institucion_id',
        'nombre',
        'rut',
        'direccion',
        'correo_administrador',
        'nombre_administrador',
        'apellido_administrador',
        'departamento_nombre_administrativo',
      ].sort(),
    );
    expect(peticion.request.body.institucion_id).toBe('inst-nueva');

    peticion.flush(respuesta());
  });

  it('AC-7: presenta el Bearer de Clerk a través del interceptor existente', async () => {
    completarFormulario();
    await enviar();

    const peticion = httpMock.expectOne(RUTA_ALTA);
    expect(peticion.request.headers.get('Authorization')).toBe('Bearer token-control');

    peticion.flush(respuesta());
  });

  it('AC-15: no envía la petición si el formulario es inválido', async () => {
    await enviar();

    httpMock.expectNone(RUTA_ALTA);
  });

  // -------------------------------------------------------------------------
  // Estado de carga
  // -------------------------------------------------------------------------

  it('AC-15: durante el alta muestra el estado de carga', async () => {
    completarFormulario();
    await enviar();

    const indicador = (fixture.nativeElement as HTMLElement).querySelector(
      '[role="status"]',
    );
    expect(indicador).withContext('indicador de carga').toBeTruthy();
    expect(botonEnviar().disabled).toBe(true);

    httpMock.expectOne(RUTA_ALTA).flush(respuesta());
    fixture.detectChanges();
  });

  // -------------------------------------------------------------------------
  // Éxito
  // -------------------------------------------------------------------------

  it('AC-7: en 201 informa el resultado del alta', async () => {
    completarFormulario();
    await enviar();

    httpMock.expectOne(RUTA_ALTA).flush(respuesta());
    fixture.detectChanges();

    const visible = texto();
    expect(visible).toContain('Institución creada');
    expect(visible).toContain('Institución Nueva');
    expect(visible).toContain('operativa');
    expect(visible).not.toContain('tenant_inst_nueva_ab12cd34');
    expect(
      (fixture.nativeElement as HTMLElement).querySelector('[role="alert"]'),
    ).toBeNull();
  });

  // -------------------------------------------------------------------------
  // Errores reales, sin fingir éxito
  // -------------------------------------------------------------------------

  it('AC-8: un 409 muestra el mensaje real y no declara éxito', async () => {
    completarFormulario();
    await enviar();

    httpMock
      .expectOne(RUTA_ALTA)
      .flush({ detail: 'La institución ya existe' }, { status: 409, statusText: 'Conflict' });
    fixture.detectChanges();

    const alerta = (fixture.nativeElement as HTMLElement).querySelector('[role="alert"]');
    expect(alerta?.textContent).toContain('La institución ya existe');
    expect(fixture.componentInstance.exito()).toBeNull();
    expect(texto()).not.toContain('operativa');
  });

  it('AC-8: un 422 por correo no registrado muestra el error real', async () => {
    completarFormulario();
    await enviar();

    httpMock
      .expectOne(RUTA_ALTA)
      .flush(
        { detail: 'El correo del Administrador no está registrado' },
        { status: 422, statusText: 'Unprocessable Entity' },
      );
    fixture.detectChanges();

    const alerta = (fixture.nativeElement as HTMLElement).querySelector('[role="alert"]');
    expect(alerta?.textContent).toContain('El correo del Administrador no está registrado');
    expect(fixture.componentInstance.exito()).toBeNull();
  });

  it('AC-8: un 503 por servicio de identidad caído muestra el error real', async () => {
    completarFormulario();
    await enviar();

    httpMock
      .expectOne(RUTA_ALTA)
      .flush(
        { detail: 'No fue posible verificar el correo del Administrador' },
        { status: 503, statusText: 'Service Unavailable' },
      );
    fixture.detectChanges();

    const alerta = (fixture.nativeElement as HTMLElement).querySelector('[role="alert"]');
    expect(alerta?.textContent).toContain('No fue posible verificar el correo del Administrador');
    expect(fixture.componentInstance.exito()).toBeNull();
  });

  it('AC-8: un 422 de validación por campo muestra el campo culpable', async () => {
    completarFormulario();
    await enviar();

    httpMock
      .expectOne(RUTA_ALTA)
      .flush(
        {
          detail: [
            {
              loc: ['body', 'correo_administrador'],
              msg: 'value is not a valid email address: invalid email',
              type: 'value_error',
            },
          ],
        },
        { status: 422, statusText: 'Unprocessable Entity' },
      );
    fixture.detectChanges();

    const alerta = (fixture.nativeElement as HTMLElement).querySelector('[role="alert"]');
    expect(alerta).withContext('alerta de error').toBeTruthy();
    expect(alerta?.textContent).toContain('Correo administrador');
    expect(alerta?.textContent).toContain('El correo no tiene un formato válido.');
    expect(fixture.componentInstance.exito()).toBeNull();
  });

  it('AC-11: un RUT opcional vacío se envía como null', async () => {
    completarFormulario({ ...DATOS_VALIDOS, rut: '' });
    await enviar();

    const peticion = httpMock.expectOne(RUTA_ALTA);
    expect(peticion.request.body.rut).toBeNull();
    peticion.flush(respuesta());
  });

  it('AC-11: un RUT con DV inválido bloquea el envío y marca el campo', async () => {
    completarFormulario({ ...DATOS_VALIDOS, rut: '76.543.210-8' });
    await enviar();

    expect(
      fixture.componentInstance.formulario.controls.rut.hasError('rutInvalido'),
    ).toBeTrue();
    httpMock.expectNone(RUTA_ALTA);
    expect(texto()).toContain('El RUT no es válido: revisa el dígito verificador.');
  });

  /**
   * Feature 031, T13/AC-14: auditoría de F-16. La medición real en 4200/8080 se
   * registra en T15; aquí se monta el alta de institución en 320 px y 288 px.
   */
  it('F-16: la raíz de Alta de institución no desborda a 320/288 px', () => {
    for (const ancho of [320, 288]) {
      const host = fixture.nativeElement as HTMLElement;
      host.style.display = 'block';
      host.style.width = `${ancho}px`;
      void host.offsetWidth;

      expect(host.clientWidth).withContext(`${ancho} px`).toBe(ancho);
      expect(host.scrollWidth)
        .withContext(`${ancho} px`)
        .toBeLessThanOrEqual(host.clientWidth);
    }
  });
});
