import assert from 'node:assert/strict'
import test from 'node:test'
import { LANGFUSE_WEB_URL } from '../src/infrastructure/constants.ts'
import {
  actionAvailability,
  langfuseWebAvailable,
} from '../src/infrastructure/viewRules.ts'

function status(overall, colima = { available: true, running: true, state: 'Running' }) {
  return {
    overall,
    colima,
    docker: { available: true },
    compose: { all_expected_running: true, all_expected_healthy: true },
    langfuse: { status: 'healthy' },
  }
}

test('running disables start and enables stop/restart', () => {
  assert.deepEqual(actionAvailability(status('running'), false), {
    start: false,
    stop: true,
    restart: true,
  })
})

test('stopped enables start and disables stop/restart', () => {
  assert.deepEqual(actionAvailability(status('stopped', { available: true, running: false, state: 'Stopped' }), false), {
    start: true,
    stop: false,
    restart: false,
  })
})

for (const overall of ['starting', 'stopping', 'unknown']) {
  test(`${overall} disables all actions`, () => {
    assert.deepEqual(actionAvailability(status(overall), false), {
      start: false,
      stop: false,
      restart: false,
    })
  })
}

test('degraded disables start and enables stop/restart', () => {
  assert.deepEqual(actionAvailability(status('degraded'), false), {
    start: false,
    stop: true,
    restart: true,
  })
})

test('failed/blocked follow known runtime state', () => {
  assert.deepEqual(actionAvailability(status('failed'), false), {
    start: false,
    stop: true,
    restart: true,
  })
  assert.deepEqual(
    actionAvailability(status('blocked', { available: true, running: false, state: 'Stopped' }), false),
    { start: true, stop: false, restart: false },
  )
  assert.deepEqual(
    actionAvailability(status('blocked', { available: false, running: false, state: 'unknown' }), false),
    { start: false, stop: false, restart: false },
  )
})

test('pending operation disables every action', () => {
  assert.deepEqual(actionAvailability(status('running'), true), {
    start: false,
    stop: false,
    restart: false,
  })
})

function webStatus({ running, health = 'healthy', includeWeb = true } = {}) {
  const value = status('running')
  value.langfuse = { status: health }
  value.compose.containers = includeWeb
    ? [
        {
          name: 'paw-langfuse-web',
          project: 'paw-langfuse',
          service: 'langfuse-web',
          running,
          status: running ? 'running' : 'exited',
          health: 'none',
          expected: true,
        },
      ]
    : []
  return value
}

test('Langfuse Web link is enabled when the web container is running and healthy', () => {
  assert.equal(langfuseWebAvailable(webStatus({ running: true, health: 'healthy' })), true)
})

test('Langfuse Web link stays enabled when the web container is running but HTTP health is unhealthy', () => {
  assert.equal(langfuseWebAvailable(webStatus({ running: true, health: 'unhealthy' })), true)
  assert.equal(langfuseWebAvailable(webStatus({ running: true, health: 'unreachable' })), true)
})

test('Langfuse Web link is disabled when the web container is stopped', () => {
  assert.equal(langfuseWebAvailable(webStatus({ running: false })), false)
})

test('Langfuse Web link is disabled when container state is missing or not loaded', () => {
  assert.equal(langfuseWebAvailable(null), false)
  assert.equal(langfuseWebAvailable(webStatus({ running: false, includeWeb: false })), false)
})

test('Langfuse shortcut has no secrets or query parameters', () => {
  assert.equal(LANGFUSE_WEB_URL, 'http://127.0.0.1:3000')
  const url = new URL(LANGFUSE_WEB_URL)
  assert.equal(url.origin, 'http://127.0.0.1:3000')
  assert.equal(url.search, '')
  assert.equal(url.hash, '')
  assert.equal(url.username, '')
  assert.equal(url.password, '')
})
