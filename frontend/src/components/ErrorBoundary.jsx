import { Component } from 'react'

import Button from './ui/Button'
import Card from './ui/Card'
import './ErrorBoundary.css'

export default class ErrorBoundary extends Component {
  state = { hasError: false }

  static getDerivedStateFromError() {
    return { hasError: true }
  }

  componentDidCatch(error, errorInfo) {
    console.error('Unhandled UI error:', error, errorInfo)
  }

  handleReload = () => {
    window.location.reload()
  }

  render() {
    if (this.state.hasError) {
      return (
        <main className="error-boundary" role="alert">
          <Card title="The application could not be loaded">
            <p className="error-boundary__message">
              An unexpected error occurred. Reload the page to try again.
            </p>
            <Button onClick={this.handleReload}>Reload page</Button>
          </Card>
        </main>
      )
    }

    return this.props.children
  }
}
