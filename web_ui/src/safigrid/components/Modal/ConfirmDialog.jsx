import Modal from './Modal'
import Button from '../Form/Button'
import { useTheme } from '../../context/ThemeContext'

const ConfirmDialog = ({ open, onClose, onConfirm, title = 'Confirm', message = 'Are you sure?', confirmText = 'Confirm', cancelText = 'Cancel', variant = 'danger', contained }) => {
  const typeMap = { danger: 'error', warning: 'warning', teal: 'success' }
  const { dark } = useTheme()

  return (
    <Modal open={open} onClose={onClose} size="sm" type={typeMap[variant] || 'error'} contained={contained}>
      <div className="flex flex-col gap-4">
        <p className={`font-brand text-sm leading-6 ${dark ? 'text-white/85' : 'text-textMain'}`}>
          {message}
        </p>
        <div className="flex gap-3">
          <Button variant={variant} onClick={onConfirm} className="flex-1">{confirmText}</Button>
          <Button variant="ghost-glass" onClick={onClose} className="flex-1">{cancelText}</Button>
        </div>
      </div>
    </Modal>
  )
}

export default ConfirmDialog
