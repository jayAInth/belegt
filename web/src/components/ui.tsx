"use client";
import { X } from "lucide-react";
import { AlertDialog, Dialog, Tooltip } from "radix-ui";
import type { ComponentProps, ReactNode } from "react";

/** A button that shows only an icon. Its label is the accessible name and the tooltip. */
export function IconButton({ label, side = "bottom", children, className = "", ...rest }: { label: string; side?: "bottom" | "right" | "left" | "top" } & ComponentProps<"button">) {
  return (
    <Tooltip.Root>
      <Tooltip.Trigger asChild>
        <button type="button" aria-label={label} className={`icon-button ${className}`} {...rest}>
          {children}
        </button>
      </Tooltip.Trigger>
      <Tooltip.Portal>
        <Tooltip.Content className="tooltip" side={side} sideOffset={6} collisionPadding={8}>
          {label}
        </Tooltip.Content>
      </Tooltip.Portal>
    </Tooltip.Root>
  );
}

export function Modal({ open, onOpenChange, title, close, children, ...rest }: { open: boolean; onOpenChange: (open: boolean) => void; title: string; close: string; children: ReactNode } & Pick<ComponentProps<typeof Dialog.Content>, "onCloseAutoFocus">) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="overlay" />
        <Dialog.Content className="modal" aria-describedby={undefined} {...rest}>
          <header>
            <Dialog.Title>{title}</Dialog.Title>
            <Dialog.Close className="icon-button" aria-label={close}>
              <X />
            </Dialog.Close>
          </header>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

/** Asks before something is lost. */
export function Confirm({ open, onOpenChange, title, text, yes, no, onYes }: { open: boolean; onOpenChange: (open: boolean) => void; title: string; text: string; yes: string; no: string; onYes: () => void }) {
  return (
    <AlertDialog.Root open={open} onOpenChange={onOpenChange}>
      <AlertDialog.Portal>
        <AlertDialog.Overlay className="overlay" />
        <AlertDialog.Content className="modal small">
          <header>
            <AlertDialog.Title>{title}</AlertDialog.Title>
          </header>
          <AlertDialog.Description>{text}</AlertDialog.Description>
          <div className="modal-foot">
            <AlertDialog.Cancel className="pill">{no}</AlertDialog.Cancel>
            <AlertDialog.Action className="pill danger" onClick={onYes}>
              {yes}
            </AlertDialog.Action>
          </div>
        </AlertDialog.Content>
      </AlertDialog.Portal>
    </AlertDialog.Root>
  );
}
