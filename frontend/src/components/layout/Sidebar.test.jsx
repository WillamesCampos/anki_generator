import { act, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, test, vi } from 'vitest'
import userEvent from '@testing-library/user-event'

import { AuthProvider } from '../../context/AuthContext'
import Sidebar from './Sidebar'

const NAV_LABELS = ['Home', 'Decks', 'Categories', 'Reports', 'AI Chat']

function installMatchMedia(matches) {
  const listeners = new Set()
  const mediaQuery = {
    matches,
    media: '(max-width: 1024px)',
    onchange: null,
    addEventListener: vi.fn((eventName, listener) => {
      if (eventName === 'change') listeners.add(listener)
    }),
    removeEventListener: vi.fn((eventName, listener) => {
      if (eventName === 'change') listeners.delete(listener)
    }),
    dispatchEvent: vi.fn(),
    emit(nextMatches) {
      this.matches = nextMatches
      listeners.forEach((listener) => listener({ matches: nextMatches }))
    },
  }

  Object.defineProperty(window, 'matchMedia', {
    configurable: true,
    value: vi.fn(() => mediaQuery),
  })

  return mediaQuery
}

function renderSidebar() {
  return render(
    <MemoryRouter>
      <AuthProvider>
        <Sidebar />
      </AuthProvider>
    </MemoryRouter>,
  )
}

describe('responsive Sidebar', () => {
  test('auto-collapses on a tablet viewport without a manual preference', () => {
    installMatchMedia(true)

    renderSidebar()

    expect(screen.getByRole('navigation')).toHaveClass('sidebar--collapsed')
  })

  test('follows viewport changes while there is no manual preference', () => {
    const mediaQuery = installMatchMedia(false)
    renderSidebar()

    act(() => mediaQuery.emit(true))

    expect(screen.getByRole('navigation')).toHaveClass('sidebar--collapsed')
  })

  test('exposes accessible state and keeps the manual preference when toggled', async () => {
    const user = userEvent.setup()
    localStorage.setItem('anki_generator_sidebar_collapsed', 'false')
    installMatchMedia(true)
    renderSidebar()

    const navigation = screen.getByRole('navigation')
    const toggle = screen.getByRole('button', { name: 'Collapse menu' })
    const navigationList = document.getElementById('sidebar-navigation-list')
    const icon = toggle.querySelector('svg')

    expect(navigation).not.toHaveClass('sidebar--collapsed')
    expect(navigationList).toBeInTheDocument()
    expect(navigationList?.tagName).toBe('UL')
    expect(toggle).toHaveAttribute('aria-expanded', 'true')
    expect(toggle).toHaveAttribute('aria-controls', 'sidebar-navigation-list')
    expect(toggle).toHaveAttribute('title', 'Collapse menu')
    expect(icon).toHaveAttribute('aria-hidden', 'true')
    expect(icon).toHaveAttribute('focusable', 'false')
    expect(icon).toHaveClass('lucide-chevrons-left')

    await user.click(toggle)

    expect(navigation).toHaveClass('sidebar--collapsed')
    expect(screen.getByRole('button', { name: 'Expand menu' })).toBe(toggle)
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    expect(toggle).toHaveAttribute('title', 'Expand menu')
    expect(toggle.querySelector('svg')).toHaveClass('lucide-chevrons-right')
    expect(localStorage.getItem('anki_generator_sidebar_collapsed')).toBe('true')
  })

  test('shows icon and name on every item when the menu is open', () => {
    localStorage.setItem('anki_generator_sidebar_collapsed', 'false')
    installMatchMedia(false)
    renderSidebar()

    NAV_LABELS.forEach((label) => {
      const link = screen.getByRole('link', { name: label })
      expect(link.querySelector('.sidebar__item-icon')).toHaveAttribute('aria-hidden', 'true')
      expect(link.querySelector('.sidebar__link-label')).toHaveTextContent(label)
    })

    const logoutButton = screen.getByRole('button', { name: 'Sign out' })
    expect(logoutButton.querySelector('.sidebar__item-icon')).toHaveAttribute('aria-hidden', 'true')
  })

  test('keeps full names and tooltips in the collapsed menu', () => {
    localStorage.setItem('anki_generator_sidebar_collapsed', 'true')
    installMatchMedia(false)
    renderSidebar()

    NAV_LABELS.forEach((label) => {
      const link = screen.getByRole('link', { name: label })
      expect(link).toHaveAttribute('aria-label', label)
      expect(link.querySelector('.sidebar__item-icon')).toBeInTheDocument()
      expect(link.querySelector('.sidebar__tooltip')).toHaveTextContent(label)
      expect(link.querySelector('.sidebar__tooltip')).toHaveAttribute('aria-hidden', 'true')
    })

    expect(screen.getByRole('button', { name: 'Sign out' })).toHaveAttribute('aria-label', 'Sign out')
  })
})
