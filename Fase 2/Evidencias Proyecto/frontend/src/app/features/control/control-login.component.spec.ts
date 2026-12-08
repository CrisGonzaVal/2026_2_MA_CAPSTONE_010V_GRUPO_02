import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { Router } from '@angular/router';

import { crearClerkFalso, InstanciaClerkFalsa } from '../../../testing/clerk-falso';
import { CARGADOR_CLERK } from '../../core/services/auth.service';
import { ControlLoginComponent } from './control-login.component';

/**
 * Login del portal `/control` (Feature 010, AC-7/AC-15): reutiliza la UI
 * prebuilt de Clerk ya embebida (`mountSignIn`) y la sesión que administra
 * `AutenticacionService`. No introduce un segundo mecanismo de sesión ni un
 * formulario propio. Tras reconocerse la sesión navega al alta de control.
 */
describe('ControlLoginComponent', () => {
  let clerk: InstanciaClerkFalsa;
  let router: jasmine.SpyObj<Router>;
  let httpMock: HttpTestingController;

  async function montar(
    opciones: { sesionActiva?: boolean } = {},
  ): Promise<ComponentFixture<ControlLoginComponent>> {
    clerk = crearClerkFalso();
    router = jasmine.createSpyObj<Router>('Router', ['navigateByUrl']);
    router.navigateByUrl.and.resolveTo(true);

    await TestBed.configureTestingModule({
      imports: [ControlLoginComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: CARGADOR_CLERK, useValue: () => Promise.resolve(clerk) },
        { provide: Router, useValue: router },
      ],
    }).compileComponents();

    httpMock = TestBed.inject(HttpTestingController);
    // Sesión preexistente: se firma antes de crear el componente para que el
    // `AutenticacionService` la reconozca durante su arranque, que es el caso
    // real (entrar a `/control` con sesión de Clerk ya activa).
    if (opciones.sesionActiva) {
      clerk.firmarSesion();
    }
    const fixture = TestBed.createComponent(ControlLoginComponent);
    fixture.detectChanges();
    await fixture.whenStable();
    return fixture;
  }

  /** Responde `/auth/me` para no dejar la petición colgada al firmar sesión. */
  function responderIdentidad(): void {
    httpMock.match(() => true).forEach((peticion) => peticion.flush({}));
  }

  afterEach(() => {
    httpMock.verify({ ignoreCancelled: true });
  });

  it('monta la UI prebuilt de Clerk, sin formulario ni login local', async () => {
    const fixture = await montar();

    expect(clerk.mountSignIn).toHaveBeenCalledTimes(1);
    const nodo = clerk.mountSignIn.calls.mostRecent().args[0] as HTMLElement;
    expect(nodo.tagName).toBe('DIV');
    expect(fixture.nativeElement.contains(nodo)).toBe(true);

    const raiz = fixture.nativeElement as HTMLElement;
    expect(raiz.querySelector('form')).toBeNull();
    expect(raiz.querySelector('input')).toBeNull();
  });

  it('presenta el logo completo azul y el h1 del portal (029, T5)', async () => {
    const fixture = await montar();
    const raiz = fixture.nativeElement as HTMLElement;
    const marca = raiz.querySelector('app-marca[data-variante="logo-completo-azul"]');
    const titulo = raiz.querySelector('h1');

    expect(marca).not.toBeNull();
    expect(marca!.querySelector('img')?.getAttribute('src')).toBe(
      'marca/logo-completo-azul.svg',
    );
    expect(marca!.querySelector('img')?.getAttribute('alt')).toBe('CompuStock ERP');
    expect(titulo).not.toBeNull();
    expect(titulo!.classList.contains('sr-only')).toBeFalse();
    expect(titulo!.textContent?.trim()).toBe('Portal de control');
    expect(raiz.textContent ?? '').toContain(
      'Inicia sesión como Superadmin para aprovisionar instituciones',
    );
  });

  it('no expone UI de registro', async () => {
    const fixture = await montar();
    const texto = (fixture.nativeElement as HTMLElement).textContent ?? '';

    expect(texto.toLowerCase()).not.toContain('registr');
  });

  it('no navega mientras no hay sesión', async () => {
    await montar();

    expect(router.navigateByUrl).not.toHaveBeenCalled();
  });

  it('tras iniciar sesión navega al alta de control', async () => {
    const fixture = await montar();

    clerk.firmarSesion();
    responderIdentidad();
    fixture.detectChanges();
    await fixture.whenStable();

    expect(router.navigateByUrl).toHaveBeenCalledWith('/control/alta');
  });

  it('fija el destino del SignIn prebuilt al alta de control, no a `/`', async () => {
    await montar();

    const props = clerk.mountSignIn.calls.mostRecent().args[1] as
      | { forceRedirectUrl?: string }
      | undefined;

    // Sin esto, Clerk redirige por su cuenta a `/` al reconocer la sesión.
    expect(props?.forceRedirectUrl).toBe('/control/alta');
  });

  it('alinea el logo y la tarjeta de Clerk en el mismo ancho y eje (029, T5)', async () => {
    const fixture = await montar();
    const raiz = fixture.nativeElement as HTMLElement;
    const nodo = clerk.mountSignIn.calls.mostRecent().args[0] as HTMLElement;
    const padre = nodo.parentElement as HTMLElement;
    const props = clerk.mountSignIn.calls.mostRecent().args[1] as
      | {
          forceRedirectUrl?: string;
          appearance?: {
            variables?: Record<string, string>;
            elements?: Record<string, string | Record<string, string>>;
          };
        }
      | undefined;

    // Mismo criterio que el login institucional, conservando el destino.
    expect(nodo.classList.contains('w-full')).toBeTrue();
    expect(padre.classList.contains('max-w-md')).toBeTrue();
    expect(props?.forceRedirectUrl).toBe('/control/alta');
    expect(props?.appearance?.variables?.['colorPrimary']).toBe('#1a85b3');
    expect(props?.appearance?.elements?.['rootBox']).toContain('w-full');
    expect(props?.appearance?.elements?.['cardBox']).toContain('w-full');
    expect(props?.appearance?.elements?.['card']).toContain('w-full');

    // El logo interno de Clerk se oculta: la marca ya está fuera de la tarjeta.
    expect(props?.appearance?.elements?.['logoBox']).toEqual({ display: 'none' });

    // El logo sigue centrado dentro del mismo bloque.
    const marca = raiz.querySelector('app-marca') as HTMLElement;
    expect(marca.closest('.flex.justify-center')).not.toBeNull();
  });

  it('con una sesión ya activa aterriza en el alta y nunca en /dashboard', async () => {
    const fixture = await montar({ sesionActiva: true });

    responderIdentidad();
    fixture.detectChanges();
    await fixture.whenStable();

    expect(router.navigateByUrl).toHaveBeenCalledWith('/control/alta');
    const destinos = router.navigateByUrl.calls.allArgs().flat();
    expect(destinos).not.toContain('/dashboard');
    expect(destinos).not.toContain('/');
  });

  it('desmonta la UI de Clerk al destruirse', async () => {
    const fixture = await montar();

    fixture.destroy();

    expect(clerk.unmountSignIn).toHaveBeenCalledTimes(1);
  });

  /**
   * Feature 031, T13/AC-14: auditoría de F-15. La medición real en 4200/8080 se
   * registra en T15; aquí se monta el login de control en 320 px y 288 px.
   */
  it('F-15: la raíz del login de control no desborda a 320/288 px', async () => {
    const fixture = await montar();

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
