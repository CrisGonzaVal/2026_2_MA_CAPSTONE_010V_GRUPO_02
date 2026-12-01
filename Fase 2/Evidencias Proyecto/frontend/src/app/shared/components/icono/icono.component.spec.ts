import { ComponentFixture, TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';

import { NgIcon } from '../../config/iconos';
import { IconoComponent } from './icono.component';

describe('IconoComponent', () => {
  let fixture: ComponentFixture<IconoComponent>;

  function crear(): void {
    fixture = TestBed.createComponent(IconoComponent);
    fixture.componentRef.setInput('nombre', 'inventario');
    fixture.detectChanges();
  }

  function icono(): HTMLElement {
    return fixture.nativeElement.querySelector('ng-icon') as HTMLElement;
  }

  function instancia(): NgIcon {
    return fixture.debugElement.query(By.directive(NgIcon)).componentInstance as NgIcon;
  }

  beforeEach(async () => {
    await TestBed.configureTestingModule({ imports: [IconoComponent] }).compileComponents();
  });

  it('publica la clave semántica en el host como data-icono', () => {
    crear();

    expect(fixture.nativeElement.getAttribute('data-icono')).toBe('inventario');
  });

  it('renderiza ng-icon con el SVG del catálogo', () => {
    crear();

    const elemento = icono();
    expect(elemento).not.toBeNull();
    expect(elemento.tagName.toLowerCase()).toBe('ng-icon');
    expect(elemento.querySelector('svg')).not.toBeNull();
  });

  it('marca el host y ng-icon como decorativos', () => {
    crear();

    expect(fixture.nativeElement.getAttribute('aria-hidden')).toBe('true');
    expect(icono().getAttribute('aria-hidden')).toBe('true');
  });

  it('usa el tamaño por defecto de 20 px', () => {
    crear();

    expect(instancia().size()).toBe('20px');
    expect(icono().style.getPropertyValue('--ng-icon__size')).toBe('20px');
  });

  it('respeta un tamaño explícito de 28 px', () => {
    crear();
    fixture.componentRef.setInput('tamano', 28);
    fixture.detectChanges();

    expect(instancia().size()).toBe('28px');
    expect(icono().style.getPropertyValue('--ng-icon__size')).toBe('28px');
  });

  it('usa el grosor por defecto de 2', () => {
    crear();

    expect(instancia().strokeWidth()).toBe(2);
    expect(icono().style.getPropertyValue('--ng-icon__stroke-width')).toBe('2');
  });

  it('respeta un grosor explícito de 1,5', () => {
    crear();
    fixture.componentRef.setInput('grosor', 1.5);
    fixture.detectChanges();

    expect(instancia().strokeWidth()).toBe(1.5);
    expect(icono().style.getPropertyValue('--ng-icon__stroke-width')).toBe('1.5');
  });

  it('marca el host como inline-flex shrink-0', () => {
    crear();

    const clases: DOMTokenList = fixture.nativeElement.classList;
    expect(clases.contains('inline-flex')).toBeTrue();
    expect(clases.contains('shrink-0')).toBeTrue();
  });
});
