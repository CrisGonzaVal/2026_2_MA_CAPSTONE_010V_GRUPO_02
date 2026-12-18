import { ComponentFixture, TestBed } from '@angular/core/testing';

import type { VarianteMarca } from '../../config/marca';
import { MarcaComponent } from './marca.component';

describe('MarcaComponent', () => {
  let fixture: ComponentFixture<MarcaComponent>;

  function crear(variante: VarianteMarca, alt: string): void {
    fixture = TestBed.createComponent(MarcaComponent);
    fixture.componentRef.setInput('variante', variante);
    fixture.componentRef.setInput('alt', alt);
    fixture.detectChanges();
  }

  function imagen(): HTMLImageElement {
    return fixture.nativeElement.querySelector('img') as HTMLImageElement;
  }

  beforeEach(async () => {
    await TestBed.configureTestingModule({ imports: [MarcaComponent] }).compileComponents();
  });

  it('resuelve la ruta de la variante y la publica en el host', () => {
    crear('logo-completo', '');

    expect(fixture.nativeElement.getAttribute('data-variante')).toBe('logo-completo');
    expect(imagen().getAttribute('src')).toBe('marca/logo-completo.svg');
  });

  it('resuelve la variante azul del login de control', () => {
    crear('logo-completo-azul', 'CompuStock ERP');

    expect(fixture.nativeElement.getAttribute('data-variante')).toBe('logo-completo-azul');
    expect(imagen().getAttribute('src')).toBe('marca/logo-completo-azul.svg');
  });

  it('admite un alt vacío cuando la marca es decorativa', () => {
    crear('isotipo', '');

    expect(imagen().getAttribute('alt')).toBe('');
  });

  it('expone el alt recibido cuando la marca tiene nombre accesible', () => {
    crear('logotipo-negativo', 'CompuStock ERP');

    expect(imagen().getAttribute('alt')).toBe('CompuStock ERP');
  });

  it('aplica al img las clases de ajuste y contención', () => {
    crear('logo-completo', '');

    const clases = imagen().classList;
    for (const clase of ['h-full', 'w-auto', 'max-w-full', 'object-contain']) {
      expect(clases.contains(clase)).toBeTrue();
    }
  });

  it('marca el host como inline-flex shrink-0', () => {
    crear('isotipo', '');

    const clases: DOMTokenList = fixture.nativeElement.classList;
    expect(clases.contains('inline-flex')).toBeTrue();
    expect(clases.contains('shrink-0')).toBeTrue();
  });
});
