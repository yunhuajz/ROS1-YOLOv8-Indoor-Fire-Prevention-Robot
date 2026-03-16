/**
 * FireBot Dashboard - Real-time monitoring with 5-10 Hz polling
 *
 * Features:
 * - DashboardPoller class with AbortController cancellation
 * - Canvas pose visualization with Y-flip for robot frame
 * - Trajectory history display
 * - 5-10 Hz frontend polling with debouncing
 *
 * Robot frame: x forward, y left
 * Canvas frame: x right, y down (origin top-left)
 */

class DashboardPoller {
    /**
     * Create a dashboard poller.
     *
     * @param {string} baseUrl - Base URL for API requests (default: '')
     * @param {number} pollIntervalMs - Polling interval in ms (default: 100 = 10 Hz)
     */
    constructor(baseUrl = '', pollIntervalMs = 100) {
        this.baseUrl = baseUrl;
        this.pollIntervalMs = pollIntervalMs;
        this.minRequestInterval = 50; // Max 20 Hz hard limit
        this.lastFetchTime = 0;
        this.pendingRequest = null;
        this.isRunning = false;
        this.logBuffer = [];
        this.maxLogEntries = 100;
        this.consecutiveErrors = 0;
        this.maxConsecutiveErrors = 5;
    }

    /**
     * Add a log entry to the console.
     *
     * @param {string} level - Log level: 'info', 'warn', 'error'
     * @param {string} message - Log message
     */
    log(level, message) {
        const timestamp = new Date().toLocaleTimeString('en-US', {
            hour12: false,
            hour: '2-digit',
            minute: '2-digit',
            second: '2-digit'
        });
        const entry = { timestamp, level, message };

        this.logBuffer.push(entry);
        if (this.logBuffer.length > this.maxLogEntries) {
            this.logBuffer.shift();
        }

        this.renderConsole();

        // Also log to browser console for debugging
        if (level === 'error') {
            console.error(`[Dashboard] ${message}`);
        } else if (level === 'warn') {
            console.warn(`[Dashboard] ${message}`);
        } else {
            console.log(`[Dashboard] ${message}`);
        }
    }

    /**
     * Render the console panel with current log buffer.
     */
    renderConsole() {
        const consoleEl = document.getElementById('console-panel');
        if (!consoleEl) return;

        consoleEl.innerHTML = this.logBuffer.map(entry =>
            `<div class="log-entry ${entry.level}">
                <span class="timestamp">${entry.timestamp}</span>
                ${this.escapeHtml(entry.message)}
            </div>`
        ).join('');

        // Auto-scroll to bottom
        consoleEl.scrollTop = consoleEl.scrollHeight;
    }

    /**
     * Escape HTML special characters.
     *
     * @param {string} text - Raw text
     * @returns {string} Escaped HTML
     */
    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    /**
     * Fetch status from the server.
     * Uses AbortController for request cancellation.
     *
     * @returns {Promise<Object|null>} Status data or null on error
     */
    async fetchStatus() {
        const now = performance.now();

        // Debounce: skip if in flight or too soon
        if (this.pendingRequest) {
            return null;
        }
        if (now - this.lastFetchTime < this.minRequestInterval) {
            return null;
        }

        this.lastFetchTime = now;

        try {
            // Create abort controller for timeout/cancellation
            const controller = new AbortController();
            const timeoutId = setTimeout(() => controller.abort(), 2000);

            this.pendingRequest = fetch(`${this.baseUrl}/api/status`, {
                signal: controller.signal,
                headers: {
                    'Accept': 'application/json'
                }
            });

            const response = await this.pendingRequest;
            clearTimeout(timeoutId);

            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }

            const data = await response.json();
            this.consecutiveErrors = 0;
            return data;

        } catch (error) {
            this.consecutiveErrors++;

            if (error.name === 'AbortError') {
                this.log('warn', 'Request timeout (2s)');
            } else {
                this.log('error', `Fetch failed: ${error.message}`);
            }

            // Stop after too many consecutive errors
            if (this.consecutiveErrors >= this.maxConsecutiveErrors) {
                this.log('error', `Too many errors (${this.consecutiveErrors}), pausing...`);
                await this.sleep(5000); // Back off for 5 seconds
                this.consecutiveErrors = 0;
            }

            return null;
        } finally {
            this.pendingRequest = null;
        }
    }

    /**
     * Sleep for specified milliseconds.
     *
     * @param {number} ms - Milliseconds to sleep
     * @returns {Promise<void>}
     */
    sleep(ms) {
        return new Promise(resolve => setTimeout(resolve, ms));
    }

    /**
     * Update the UI with new data.
     *
     * @param {Object} data - Status data from server
     */
    updateUI(data) {
        // Status indicator and data age
        const indicator = document.getElementById('status-indicator');
        const ageEl = document.getElementById('data-age');

        // Calculate maximum data age across all sources
        const ages = [
            data.pose_age_ms,
            data.fire_age_ms,
            data.mission_age_ms
        ].filter(age => age >= 0);

        const maxAge = ages.length > 0 ? Math.max(...ages) : -1;
        ageEl.textContent = maxAge >= 0 ? Math.round(maxAge) : '--';

        // Update status indicator based on data freshness
        if (maxAge < 0) {
            indicator.className = 'error';
            ageEl.className = 'data-age';
        } else if (maxAge > 500) {
            indicator.className = 'stale';
            ageEl.className = 'data-age stale';
        } else {
            indicator.className = 'connected';
            ageEl.className = 'data-age';
        }

        // Update pose panel
        if (data.pose) {
            document.getElementById('pose-xy').textContent =
                `(${data.pose.x.toFixed(2)}, ${data.pose.y.toFixed(2)})`;
            document.getElementById('pose-yaw').textContent =
                `${(data.pose.yaw * 180 / Math.PI).toFixed(1)} deg`;
        }

        // Update fire panel
        if (data.fire) {
            const fireStatus = data.fire.detected ? 'DETECTED' : 'CLEAR';
            document.getElementById('fire-status').textContent = fireStatus;
            document.getElementById('fire-confidence').textContent =
                `${(data.fire.confidence * 100).toFixed(1)}%`;
            document.getElementById('fire-latency').textContent =
                `${data.fire.inference_latency_ms.toFixed(1)} ms`;

            const fireIndicator = document.getElementById('fire-indicator');
            fireIndicator.textContent = data.fire.detected ? 'FIRE DETECTED' : 'NO FIRE DETECTED';
            fireIndicator.className = data.fire.detected
                ? 'detection-status detected'
                : 'detection-status clear';
        }

        // Update mission panel
        if (data.mission) {
            const stateEl = document.getElementById('mission-state');
            stateEl.textContent = data.mission.state;
            stateEl.className = `state-badge ${data.mission.state}`;

            document.getElementById('mission-progress').textContent =
                `${(data.mission.progress * 100).toFixed(0)}%`;
            document.getElementById('progress-bar').style.width =
                `${data.mission.progress * 100}%`;
            document.getElementById('blind-dist').textContent =
                `${data.mission.blind_distance.toFixed(2)} m`;
            document.getElementById('marker-visible').textContent =
                data.mission.marker_visible ? 'YES' : 'NO';
            document.getElementById('marker-dist').textContent =
                data.mission.marker_distance >= 0
                    ? `${data.mission.marker_distance.toFixed(2)} m`
                    : '--';
        }

        // Draw visualization
        if (data.pose && data.pose_history) {
            this.drawPose(data.pose, data.pose_history);
        }
    }

    /**
     * Draw robot pose and trajectory on canvas.
     * Uses Y-flip to convert from robot frame to canvas frame.
     *
     * @param {Object} pose - Current pose {x, y, yaw}
     * @param {Array} history - Array of [x, y, yaw, timestamp] points
     */
    drawPose(pose, history) {
        const canvas = document.getElementById('pose-canvas');
        if (!canvas) return;

        const ctx = canvas.getContext('2d');
        const width = canvas.width;
        const height = canvas.height;

        // Clear canvas
        ctx.fillStyle = '#0f3460';
        ctx.fillRect(0, 0, width, height);

        // Draw grid
        ctx.strokeStyle = '#1a4a7a';
        ctx.lineWidth = 1;
        for (let i = 0; i < width; i += 50) {
            ctx.beginPath();
            ctx.moveTo(i, 0);
            ctx.lineTo(i, height);
            ctx.stroke();
        }
        for (let i = 0; i < height; i += 50) {
            ctx.beginPath();
            ctx.moveTo(0, i);
            ctx.lineTo(width, i);
            ctx.stroke();
        }

        // Coordinate transform: center origin, flip Y for robot frame
        // Robot: x forward, y left
        // Canvas: x right, y down
        const scale = 50; // pixels per meter
        const centerX = width / 2;
        const centerY = height / 2;

        ctx.save();
        ctx.translate(centerX, centerY);
        ctx.scale(scale, -scale); // Flip Y for robot frame

        // Draw trajectory history
        if (history && history.length > 1) {
            ctx.beginPath();
            ctx.strokeStyle = 'rgba(100, 200, 255, 0.5)';
            ctx.lineWidth = 0.02; // Scaled by transform

            let firstPoint = true;
            history.forEach(point => {
                const [x, y] = point;
                if (firstPoint) {
                    ctx.moveTo(x, y);
                    firstPoint = false;
                } else {
                    ctx.lineTo(x, y);
                }
            });
            ctx.stroke();

            // Draw history points
            ctx.fillStyle = 'rgba(100, 200, 255, 0.3)';
            history.forEach(point => {
                const [x, y] = point;
                ctx.beginPath();
                ctx.arc(x, y, 0.03, 0, 2 * Math.PI);
                ctx.fill();
            });
        }

        // Draw robot position
        ctx.beginPath();
        ctx.fillStyle = '#00ff88';
        ctx.arc(pose.x, pose.y, 0.08, 0, 2 * Math.PI); // 8cm radius
        ctx.fill();

        // Draw yaw direction arrow
        ctx.beginPath();
        ctx.strokeStyle = '#00ff88';
        ctx.lineWidth = 0.02;
        const arrowLen = 0.25;
        ctx.moveTo(pose.x, pose.y);
        ctx.lineTo(
            pose.x + arrowLen * Math.cos(pose.yaw),
            pose.y + arrowLen * Math.sin(pose.yaw)
        );
        ctx.stroke();

        // Draw arrowhead
        ctx.beginPath();
        const headLen = 0.08;
        const angle = pose.yaw;
        ctx.moveTo(pose.x + arrowLen * Math.cos(angle), pose.y + arrowLen * Math.sin(angle));
        ctx.lineTo(
            pose.x + arrowLen * Math.cos(angle) - headLen * Math.cos(angle - Math.PI / 6),
            pose.y + arrowLen * Math.sin(angle) - headLen * Math.sin(angle - Math.PI / 6)
        );
        ctx.moveTo(pose.x + arrowLen * Math.cos(angle), pose.y + arrowLen * Math.sin(angle));
        ctx.lineTo(
            pose.x + arrowLen * Math.cos(angle) - headLen * Math.cos(angle + Math.PI / 6),
            pose.y + arrowLen * Math.sin(angle) - headLen * Math.sin(angle + Math.PI / 6)
        );
        ctx.stroke();

        ctx.restore();

        // Draw scale indicator (fixed screen space)
        ctx.fillStyle = '#fff';
        ctx.font = '12px sans-serif';
        ctx.fillText('1m', centerX + scale - 15, height - 15);
        ctx.beginPath();
        ctx.strokeStyle = '#fff';
        ctx.lineWidth = 2;
        ctx.moveTo(centerX, height - 20);
        ctx.lineTo(centerX + scale, height - 20);
        ctx.stroke();
    }

    /**
     * Main polling loop.
     */
    async start() {
        this.isRunning = true;
        this.log('info', 'Dashboard polling started (10 Hz)');

        // Detect server port
        this.detectServerPort();

        const loop = async () => {
            if (!this.isRunning) return;

            const data = await this.fetchStatus();
            if (data) {
                this.updateUI(data);
            }

            // Schedule next poll
            setTimeout(() => loop(), this.pollIntervalMs);
        };

        loop();
    }

    /**
     * Detect and display the server port.
     */
    detectServerPort() {
        const portEl = document.getElementById('server-port');
        if (portEl) {
            const port = window.location.port || '80';
            portEl.textContent = `:${port}`;
        }
    }

    /**
     * Stop the polling loop.
     */
    stop() {
        this.isRunning = false;
        if (this.pendingRequest) {
            // Abort pending request if possible
            // Note: fetch abort requires AbortController which we use
        }
        this.log('info', 'Dashboard polling stopped');
    }
}

// =============================================================================
// Initialization
// =============================================================================

document.addEventListener('DOMContentLoaded', () => {
    // Create poller with 10 Hz polling (100ms interval)
    const poller = new DashboardPoller('', 100);

    // Start polling
    poller.start();

    // Handle page visibility changes (pause when tab hidden)
    document.addEventListener('visibilitychange', () => {
        if (document.hidden) {
            poller.log('info', 'Tab hidden, continuing background polling');
        }
    });

    // Handle page unload
    window.addEventListener('beforeunload', () => {
        poller.stop();
    });

    // Expose to global for debugging
    window.dashboardPoller = poller;
});
