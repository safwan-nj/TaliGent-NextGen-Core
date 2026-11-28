import { Alert, Badge, toast, Button, ComponentShowcase } from '../components'

const codeNotif = `<ToastContainer />
<Button onClick={() => toast.success('Done')} />
<Alert type="success" />
<Badge variant="success">Active</Badge>`

const NotificationsPage = () => {
  return (
    <ComponentShowcase title="Notifications & Alerts" description="Global toast (success/error/warning/info), inline alerts (4 types + dismissible), badges (6 color variants)." code={codeNotif}>
      <div className="flex flex-wrap gap-3">
        <Button onClick={() => toast.success('Operation completed!')}>Success Toast</Button>
        <Button variant="danger" onClick={() => toast.error('Something went wrong!')}>Error Toast</Button>
        <Button variant="brand-light" onClick={() => toast.warning('Please check your input.')}>Warning Toast</Button>
        <Button onClick={() => toast.info('Information message.', { duration: 6000 })}>Info Toast</Button>
      </div>
      <div className="mt-6 flex flex-col gap-3">
        <Alert type="success" message="Data saved" description="Your changes have been applied." dismissible />
        <Alert type="error" message="Connection failed" description="Check your network settings." />
        <Alert type="warning" message="Disk space low" description="You have less than 1GB remaining." />
        <Alert type="info" message="New update available" description="Version 2.0 is ready to install." />
      </div>
      <div className="mt-4 flex flex-wrap gap-2">
        <Badge>Default</Badge>
        <Badge variant="success">Active</Badge>
        <Badge variant="error">Inactive</Badge>
        <Badge variant="warning">Pending</Badge>
        <Badge variant="info">Info</Badge>
        <Badge variant="brand">Brand</Badge>
      </div>
    </ComponentShowcase>
  )
}

export default NotificationsPage


