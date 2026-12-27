import { useState, type ReactElement } from "react"
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog"
import { buttonVariants } from "@/components/ui/button"
import type { Impact } from "@/lib/impact"

/**
 * Confirm a write with its affected-scope text. `impact` runs when the
 * trigger is pressed; returning null skips the dialog and confirms directly.
 * Focus returns to the trigger when the dialog closes.
 */
export function ConfirmDialog({
  trigger,
  impact,
  onConfirm,
}: {
  trigger: ReactElement
  impact: () => Impact | null | Promise<Impact | null>
  onConfirm: () => void | Promise<void>
}) {
  const [open, setOpen] = useState(false)
  const [current, setCurrent] = useState<Impact | null>(null)

  const onOpenChange = (next: boolean) => {
    if (!next) {
      setOpen(false)
      return
    }
    void Promise.resolve(impact()).then((value) => {
      if (value) {
        setCurrent(value)
        setOpen(true)
      } else {
        void onConfirm()
      }
    })
  }

  return (
    <AlertDialog open={open} onOpenChange={onOpenChange}>
      <AlertDialogTrigger asChild>{trigger}</AlertDialogTrigger>
      {current ? (
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{current.title}</AlertDialogTitle>
            <AlertDialogDescription>{current.description}</AlertDialogDescription>
          </AlertDialogHeader>
          {current.details.length ? (
            <ul className="list-disc pl-5 text-sm">
              {current.details.map((detail) => (
                <li key={detail}>{detail}</li>
              ))}
            </ul>
          ) : null}
          {current.warnings.map((warning) => (
            <p key={warning} className="text-sm font-medium text-destructive">
              Warning: {warning}
            </p>
          ))}
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction
              className={current.destructive ? buttonVariants({ variant: "destructive" }) : undefined}
              onClick={() => void onConfirm()}
            >
              {current.confirmLabel}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      ) : null}
    </AlertDialog>
  )
}
