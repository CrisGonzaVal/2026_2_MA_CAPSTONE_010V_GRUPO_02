import { NgClass } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  computed,
  effect,
  inject,
  signal,
  viewChild,
} from '@angular/core';
import { Router } from '@angular/router';

import { NotificacionService } from '../../../core/services/notificacion.service';
import type { NombreIcono } from '../../config/iconos';
import { AccionPendiente, Notificacion } from '../../interfaces';
import { IconoComponent } from '../icono/icono.component';
import { fechaRelativa } from '../../utils/fecha-relativa';

/** Icono del tipo técnico del catálogo cerrado (spec 016 §5). */
const ICONOS_POR_TIPO: Readonly<Record<string, NombreIcono>> = {
  pedido_creado: 'nuevo',
  pedido_editado: 'editar',
  pedido_aprobado: 'aprobado',
  pedido_retirado: 'retirado',
  pedido_confirmado: 'confirmado',
  pedido_anulado: 'anulado',
  pedido_rechazado: 'rechazado',
  pedido_cambio_estado: 'actualizado',
  pedido_desbloqueado: 'desbloqueado',
};

/** Texto de la acción vigente del destinatario (spec 016 §6). */
const TEXTOS_ACCION: Readonly<Record<AccionPendiente, string>> = {
  aprobar: 'Pendiente de tu aprobación',
  retirar: 'Pendiente de retiro',
  esperar_stock: 'Esperando stock',
  confirmar_entrega: 'Pendiente de confirmar entrega',
};

/** Pestañas del panel (spec 016 §10.2; AC-16): todas o solo las no leídas. */
export type PestanaNotificaciones = 'todas' | 'no_leidas';

interface OpcionPestana {
  readonly id: PestanaNotificaciones;
  readonly etiqueta: string;
  readonly conteo: number;
}

/** Controles que participan de la trampa de foco del diálogo modal. */
const SELECTOR_ENFOCABLES =
  'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

/**
 * Campana de notificaciones in-app del shell institucional (Feature 016, T6).
 *
 * Presenta el contador de no leídas y el panel con la lista personal. **No
 * posee estado de negocio ni abre conexiones**: todo sale de
 * `NotificacionService`, que es el único dueño del contador del servidor. El
 * panel es un `<dialog>` abierto con `showModal()` (D-9): el top layer escapa
 * del `overflow-hidden`/`contain:paint` del shell, de modo que el panel no queda
 * recortado, y aporta `Esc`, backdrop y trampa de foco nativos.
 *
 * El inicio y la parada del servicio viven en la shell (`AppComponent`), porque
 * la campana se desmonta cuando el servicio queda `oculta`; si el propio
 * componente llamara a `detener()` en `ngOnDestroy`, el reinicio de estado
 * volvería a montarla y produciría un ciclo de peticiones.
 */
@Component({
  selector: 'app-campana-notificaciones',
  standalone: true,
  imports: [IconoComponent, NgClass],
  templateUrl: './campana-notificaciones.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class CampanaNotificacionesComponent {
  readonly servicio = inject(NotificacionService);
  private readonly router = inject(Router);

  readonly dialogo = viewChild.required<ElementRef<HTMLDialogElement>>('dialogo');
  readonly botonCampana =
    viewChild.required<ElementRef<HTMLButtonElement>>('botonCampana');
  readonly zonaLista = viewChild.required<ElementRef<HTMLElement>>('zonaLista');

  /** `true` mientras el panel está abierto; el `effect` sincroniza el `<dialog>`. */
  readonly abierto = signal(false);

  /** Pestaña activa del panel: «Todas» por defecto. */
  readonly pestana = signal<PestanaNotificaciones>('todas');

  readonly noLeidas = this.servicio.noLeidas;
  readonly lista = this.servicio.notificaciones;
  readonly total = this.servicio.total;
  readonly cargando = this.servicio.cargando;
  readonly error = this.servicio.error;
  readonly estado = this.servicio.estado;

  /**
   * Conteos de las pestañas: «Todas» usa el `total` y «No leídas» el
   * `no_leidas`; ambos son del servidor, no de la página cargada (AC-16).
   */
  readonly pestanas = computed<readonly OpcionPestana[]>(() => [
    { id: 'todas', etiqueta: 'Todas', conteo: this.total() },
    { id: 'no_leidas', etiqueta: 'No leídas', conteo: this.noLeidas() },
  ]);

  /** Página visible según la pestaña; el filtro es local sobre lo ya cargado. */
  readonly listaVisible = computed(() =>
    this.pestana() === 'todas'
      ? this.lista()
      : this.lista().filter((notificacion) => !notificacion.leida),
  );

  /** Nombre accesible del `tabpanel` de la pestaña activa. */
  readonly etiquetaPanel = computed(() => `pestana-${this.pestana()}`);

  /** Badge: `0` se oculta y desde 100 muestra `99+` (spec §10.1). */
  readonly etiquetaBadge = computed(() =>
    this.noLeidas() > 99 ? '99+' : `${this.noLeidas()}`,
  );

  /** Nombre accesible con el número real, aunque el badge muestre `99+`. */
  readonly etiquetaBoton = computed(
    () => `Notificaciones: ${this.noLeidas()} sin leer`,
  );

  /** Región `aria-live` que anuncia el cambio de contador (spec §10.1). */
  readonly anuncioContador = computed(() =>
    this.noLeidas() === 0
      ? 'No tienes notificaciones sin leer'
      : `Tienes ${this.noLeidas()} notificaciones sin leer`,
  );

  readonly puedeMarcarTodas = computed(() => this.noLeidas() > 0);
  readonly hayMas = computed(() => this.lista().length < this.total());
  readonly vacio = computed(
    () =>
      !this.cargando() &&
      this.error() === null &&
      this.listaVisible().length === 0,
  );
  readonly enPausa = computed(() => this.estado() === 'degradado');

  /** Vacío de la pestaña: distingue «no hay avisos» de «no hay no leídas». */
  readonly mensajeVacio = computed(() => {
    if (this.pestana() === 'todas') {
      return 'No tienes notificaciones';
    }
    return this.noLeidas() > 0
      ? 'No hay notificaciones sin leer en lo cargado'
      : 'No tienes notificaciones sin leer';
  });

  constructor() {
    // El `<dialog>` vive siempre en el DOM; esta señal solo lo abre y lo cierra.
    // `showModal()` es obligatorio (D-9): un panel no modal no garantiza el top
    // layer y quedaría recortado por el `contain:paint` del shell.
    effect(() => {
      const abierto = this.abierto();
      const nativo = this.dialogo().nativeElement;
      if (abierto && !nativo.open) {
        nativo.showModal();
        this.enfocarInicial(nativo);
      }
      if (!abierto && nativo.open) {
        nativo.close();
      }
    });
  }

  alternar(): void {
    if (this.abierto()) {
      this.cerrar();
    } else {
      this.abierto.set(true);
    }
  }

  /** Cierra el panel y devuelve el foco a la campana (spec §10.2). */
  cerrar(): void {
    const nativo = this.dialogo().nativeElement;
    if (nativo.open) {
      nativo.close();
    }
    this.abierto.set(false);
    this.botonCampana().nativeElement.focus();
  }

  /** `Esc`: se intercepta para cerrar por el mismo camino y restaurar el foco. */
  alCancelar(evento: Event): void {
    evento.preventDefault();
    this.cerrar();
  }

  /** Sincroniza la señal cuando el diálogo se cierra por fuera del componente. */
  alCerrarNativo(): void {
    this.abierto.set(false);
  }

  /** Cambia la pestaña activa (los conteos siguen siendo del servidor). */
  seleccionarPestana(pestana: PestanaNotificaciones): void {
    this.pestana.set(pestana);
  }

  /**
   * Navegación por teclado del `tablist` (APG): flechas y Home/End mueven la
   * selección y el foco entre «Todas» y «No leídas».
   */
  alNavegarPestanas(evento: KeyboardEvent): void {
    const teclas = ['ArrowRight', 'ArrowLeft', 'Home', 'End'];
    if (!teclas.includes(evento.key)) {
      return;
    }
    const opciones = this.pestanas();
    if (opciones.length === 0) {
      return;
    }
    const actual = Math.max(
      0,
      opciones.findIndex((opcion) => opcion.id === this.pestana()),
    );
    let destino = actual;
    if (evento.key === 'ArrowRight') {
      destino = (actual + 1) % opciones.length;
    } else if (evento.key === 'ArrowLeft') {
      destino = (actual - 1 + opciones.length) % opciones.length;
    } else if (evento.key === 'Home') {
      destino = 0;
    } else {
      destino = opciones.length - 1;
    }

    evento.preventDefault();
    const id = opciones[destino].id;
    this.pestana.set(id);
    this.dialogo()
      .nativeElement.querySelector<HTMLElement>(`#pestana-${id}`)
      ?.focus();
  }

  /**
   * Trampa de foco del `<dialog>` modal: además del confinamiento nativo de
   * `showModal()`, Tab en el último control vuelve al primero y Shift+Tab en el
   * primero salta al último (spec §10.2).
   */
  alPresionarTecla(evento: KeyboardEvent): void {
    if (evento.key !== 'Tab') {
      return;
    }
    const nativo = this.dialogo().nativeElement;
    const enfocables = Array.from(
      nativo.querySelectorAll<HTMLElement>(SELECTOR_ENFOCABLES),
    ).filter((elemento) => elemento.tabIndex >= 0);
    if (enfocables.length === 0) {
      return;
    }

    const primero = enfocables[0];
    const ultimo = enfocables[enfocables.length - 1];
    const activo = document.activeElement;

    if (evento.shiftKey && activo === primero) {
      evento.preventDefault();
      ultimo.focus();
    } else if (!evento.shiftKey && activo === ultimo) {
      evento.preventDefault();
      primero.focus();
    }
  }

  /**
   * Clic en el fondo: el navegador entrega al `<dialog>` los clics del
   * `::backdrop`; cualquier clic cuyo destino sea el propio diálogo (y no un
   * hijo) se considera fuera del panel.
   */
  alClicFondo(evento: MouseEvent): void {
    if (evento.target === this.dialogo().nativeElement) {
      this.cerrar();
    }
  }

  /**
   * Abre el pedido del aviso. Si no estaba leída, primero la marca; un fallo del
   * `PATCH` deja el contador del servidor intacto y muestra el error, pero no
   * bloquea la navegación (spec §10.2).
   */
  async alElegir(notificacion: Notificacion): Promise<void> {
    if (!notificacion.leida) {
      await this.servicio.marcarLeida(notificacion.notificacion_id);
    }
    this.cerrar();
    await this.router.navigate(['/tickets', notificacion.ticket_id]);
  }

  /** Marca todas; el badge queda en el `no_leidas` real que devuelve el servidor. */
  async marcarTodas(): Promise<void> {
    if (!this.puedeMarcarTodas()) {
      return;
    }
    await this.servicio.marcarTodas();
  }

  /** Anexa la página siguiente conservando la posición de scroll del panel. */
  async cargarMas(): Promise<void> {
    const zona = this.zonaLista().nativeElement;
    const posicion = zona.scrollTop;
    await this.servicio.cargarMas();
    zona.scrollTop = posicion;
  }

  reintentar(): void {
    void this.servicio.obtener();
  }

  iconoTipo(tipo: string): NombreIcono {
    return ICONOS_POR_TIPO[tipo] ?? 'campana';
  }

  textoAccion(accion: AccionPendiente | null): string | null {
    return accion === null ? null : TEXTOS_ACCION[accion];
  }

  fecha(fechaCreacion: string): string {
    return fechaRelativa(fechaCreacion);
  }

  /** `aria-label` del ítem: el estado de lectura no depende solo del color. */
  etiquetaItem(notificacion: Notificacion): string {
    const partes = [
      notificacion.titulo,
      notificacion.mensaje,
      fechaRelativa(notificacion.fecha_creacion),
    ]
      .map((parte) => parte.trim().replace(/\.$/, ''))
      .filter((parte) => parte.length > 0);
    if (!notificacion.leida) {
      partes.push('no leída');
    }
    return partes.join('. ');
  }

  /** Primer foco útil: primer ítem, «Marcar todas» habilitado o cerrar. */
  private enfocarInicial(nativo: HTMLDialogElement): void {
    const selectores = ['[data-primer-item]', '[data-marcar-todas]', '[data-cerrar]'];
    for (const selector of selectores) {
      const candidato = nativo.querySelector<HTMLElement>(selector);
      if (candidato !== null && !(candidato as HTMLButtonElement).disabled) {
        candidato.focus();
        return;
      }
    }
  }
}
