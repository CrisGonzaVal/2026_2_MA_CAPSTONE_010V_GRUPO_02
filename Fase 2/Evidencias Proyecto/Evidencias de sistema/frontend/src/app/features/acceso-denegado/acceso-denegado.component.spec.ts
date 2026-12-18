import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { AccesoDenegadoComponent } from './acceso-denegado.component';

/**
 * El estado dedicado de AC-2 comunica el permiso insuficiente sin cerrar sesión
 * ni enviar a `/login`, y ofrece una salida operativa a una sección permitida.
 */
describe('AccesoDenegadoComponent', () => {
  let fixture: ComponentFixture<AccesoDenegadoComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [AccesoDenegadoComponent],
      providers: [provideRouter([])],
    }).compileComponents();

    fixture = TestBed.createComponent(AccesoDenegadoComponent);
    fixture.detectChanges();
  });

  it('muestra el mensaje de acceso denegado', () => {
    const texto = fixture.nativeElement.textContent;

    expect(texto).toContain('Acceso denegado');
    expect(texto).toContain('Tu rol actual no tiene permiso');
    expect(texto).not.toContain('Inicia sesión');
  });

  it('ofrece volver al dashboard sin enlazar a /login', () => {
    const enlaces: HTMLAnchorElement[] = Array.from(
      fixture.nativeElement.querySelectorAll('a'),
    );

    const destinos = enlaces.map((enlace) => enlace.getAttribute('href') ?? '');
    expect(destinos).toContain('/dashboard');
    expect(destinos).not.toContain('/login');
  });

  it('pinta candado y volver con claves semánticas y escala 28/16 (029, T6)', () => {
    const raiz = fixture.nativeElement as HTMLElement;
    const candado = raiz.querySelector('app-icono[data-icono="candado"]');
    const volver = raiz.querySelector('a app-icono[data-icono="volver"]');

    expect(candado).not.toBeNull();
    expect(
      (candado!.querySelector('ng-icon') as HTMLElement | null)?.style.getPropertyValue(
        '--ng-icon__size',
      ),
    ).toBe('28px');
    expect(volver).not.toBeNull();
    expect(
      (volver!.querySelector('ng-icon') as HTMLElement | null)?.style.getPropertyValue(
        '--ng-icon__size',
      ),
    ).toBe('16px');
  });

  /**
   * Feature 031, T14/AC-14: auditoría de F-21. La medición real como Solicitante
   * en 4200/8080 se registra en T15; aquí se monta la raíz en 320 px y 288 px.
   */
  it('F-21: la raíz de acceso denegado no desborda a 320/288 px', () => {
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
