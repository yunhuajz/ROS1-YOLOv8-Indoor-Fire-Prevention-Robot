/**
 * FireBot Waypoint Visualization - Canvas-based 2D waypoint and robot display
 *
 * Features:
 * - WaypointVisualizer class with coordinate transforms
 * - robotToCanvas() - transform from robot frame to canvas frame
 * - canvasToRobot() - inverse transform from canvas to robot frame
 * - Y-flip transform using ctx.scale(1, -1) for robot frame compatibility
 * - Real-time robot position overlay via /api/status polling
 * - Scale factor: 50 pixels/meter default
 *
 * Robot frame: x forward, y left
 * Canvas frame: x right, y down (origin top-left)
 */

class WaypointVisualizer {
    /**
     * Create a waypoint visualizer.
     *
     * @param {string} canvasId - Canvas element ID
     * @param {Object} options - Configuration options
     * @param {number} options.scale - Pixels per meter (default: 50)
     * @param {number} options.pollIntervalMs - Polling interval (default: 200ms = 5 Hz)
     * @param {string} options.baseUrl - Base URL for API (default: '')
     */
    constructor(canvasId, options = {}) {
        this.canvas = document.getElementById(canvasId);
        if (!this.canvas) {
            throw new Error(`Canvas element with ID '${canvasId}' not found`);
        }

        this.ctx = this.canvas.getContext('2d');
        this.scale = options.scale || 50; // pixels per meter
        this.pollIntervalMs = options.pollIntervalMs || 200;
        this.baseUrl = options.baseUrl || '';

        // State
        this.waypoints = new Map(); // id -> {x, y, yaw, timestamp}
        this.robotPose = { x: 0, y: 0, yaw: 0 };
        this.isRunning = false;
        this.pendingRequest = null;
        this.lastFetchTime = 0;
        this.minRequestInterval = 50; // Max 20 Hz hard limit
        this.consecutiveErrors = 0;
        this.maxConsecutiveErrors = 5;

        // Load waypoints on init
        this.loadWaypoints();
    }

    /**
     * Transform robot coordinates to canvas coordinates.
     *
     * Robot frame: x forward, y left (origin at robot start)
     * Canvas frame: x right, y down (origin at center of canvas)
     *
     * @param {number} robotX - Robot X coordinate (meters)
     * @param {number} robotY - Robot Y coordinate (meters)
     * @returns {Object} {x, y} Canvas coordinates in pixels
     */
    robotToCanvas(robotX, robotY) {
        const centerX = this.canvas.width / 2;
        const centerY = this.canvas.height / 2;

        // Apply scale and Y-flip for robot frame compatibility
        // Robot x is forward (up in canvas), y is left (left in canvas)
        // Canvas x is right, y is down
        // After ctx.scale(1, -1): robot x -> canvas x, robot y -> -canvas y
        // So: canvasX = centerX + robotX * scale
        //     canvasY = centerY - robotY * scale (before flip)
        // After flip: robotY maps to negative canvasY direction

        const canvasX = centerX + robotX * this.scale;
        const canvasY = centerY - robotY * this.scale;

        return { x: canvasX, y: canvasY };
    }

    /**
     * Transform canvas coordinates to robot coordinates.
     * Inverse of robotToCanvas.
     *
     * @param {number} canvasX - Canvas X coordinate (pixels)
     * @param {number} canvasY - Canvas Y coordinate (pixels)
     * @returns {Object} {x, y} Robot coordinates in meters
     */
    canvasToRobot(canvasX, canvasY) {
        const centerX = this.canvas.width / 2;
        const centerY = this.canvas.height / 2;

        // Inverse transform
        const robotX = (canvasX - centerX) / this.scale;
        const robotY = -(canvasY - centerY) / this.scale;

        return { x: robotX, y: robotY };
    }

    /**
     * Load waypoints from YAML file or API endpoint.
     * Attempts to fetch from /api/waypoints first, falls back to inline data.
     *
     * @returns {Promise<Map>} Map of waypoint id to waypoint data
     */
    async loadWaypoints() {
        try {
            // Try to fetch from API first
            const response = await fetch(`${this.baseUrl}/api/waypoints`, {
                headers: { 'Accept': 'application/json' }
            });

            if (response.ok) {
                const data = await response.json();
                if (data.waypoints) {
                    this.waypoints = new Map(Object.entries(data.waypoints).map(([id, wp]) => [
                        parseInt(id),
                        { ...wp, id: parseInt(id) }
                    ]));
                    console.log(`[WaypointViz] Loaded ${this.waypoints.size} waypoints from API`);
                    this.updateWaypointList();
                    return this.waypoints;
                }
            }
        } catch (error) {
            console.warn('[WaypointViz] API fetch failed, using fallback data:', error.message);
        }

        // Fallback: use inline waypoint data
        // This matches the format from waypoint_database.yaml
        const fallbackWaypoints = {
            0: { x: 0.0, y: 0.0, yaw: 0.0, timestamp: 1710412800.0 },
            1: { x: 2.5, y: 0.0, yaw: 1.57, timestamp: 1710412801.0 },
            2: { x: 2.5, y: 2.0, yaw: 3.14, timestamp: 1710412802.0 }
        };

        this.waypoints = new Map(Object.entries(fallbackWaypoints).map(([id, wp]) => [
            parseInt(id),
            { ...wp, id: parseInt(id) }
        ]));

        console.log(`[WaypointViz] Loaded ${this.waypoints.size} waypoints from fallback`);
        this.updateWaypointList();
        return this.waypoints;
    }

    /**
     * Update the waypoint list display in the info panel.
     */
    updateWaypointList() {
        const listEl = document.getElementById('waypoint-list');
        if (!listEl) return;

        listEl.innerHTML = '';

        // Sort waypoints by ID
        const sortedWaypoints = Array.from(this.waypoints.entries())
            .sort((a, b) => a[0] - b[0]);

        sortedWaypoints.forEach(([id, wp]) => {
            const item = document.createElement('div');
            item.className = 'waypoint-item';
            item.innerHTML = `
                <div class="wp-id">Waypoint ${id}</div>
                <div class="wp-coords">x: ${wp.x.toFixed(2)}, y: ${wp.y.toFixed(2)}</div>
                <div class="wp-coords">yaw: ${(wp.yaw * 180 / Math.PI).toFixed(1)} deg</div>
            `;
            listEl.appendChild(item);
        });
    }

    /**
     * Draw the complete waypoint visualization.
     * Called on each animation frame or when data updates.
     */
    drawWaypoints() {
        const ctx = this.ctx;
        const width = this.canvas.width;
        const height = this.canvas.height;

        // Clear canvas
        ctx.fillStyle = '#0f3460';
        ctx.fillRect(0, 0, width, height);

        // Draw grid
        this.drawGrid();

        // Set up coordinate transform
        // Center origin, flip Y for robot frame compatibility
        const centerX = width / 2;
        const centerY = height / 2;

        ctx.save();
        ctx.translate(centerX, centerY);
        ctx.scale(this.scale, -this.scale); // Flip Y for robot frame

        // Draw coordinate axes
        this.drawAxes();

        // Draw waypoints
        this.drawWaypointMarkers();

        // Draw robot position
        this.drawRobot();

        ctx.restore();

        // Draw scale indicator (fixed screen space, not transformed)
        this.drawScaleIndicator();
    }

    /**
     * Draw the background grid.
     */
    drawGrid() {
        const ctx = this.ctx;
        const width = this.canvas.width;
        const height = this.canvas.height;

        ctx.strokeStyle = '#1a4a7a';
        ctx.lineWidth = 1;

        // Draw vertical lines
        for (let i = 0; i < width; i += this.scale) {
            ctx.beginPath();
            ctx.moveTo(i, 0);
            ctx.lineTo(i, height);
            ctx.stroke();
        }

        // Draw horizontal lines
        for (let i = 0; i < height; i += this.scale) {
            ctx.beginPath();
            ctx.moveTo(0, i);
            ctx.lineTo(width, i);
            ctx.stroke();
        }
    }

    /**
     * Draw coordinate axes at the origin.
     */
    drawAxes() {
        const ctx = this.ctx;

        // X axis (red) - forward in robot frame
        ctx.beginPath();
        ctx.strokeStyle = '#ff4444';
        ctx.lineWidth = 0.04; // Scaled by transform
        ctx.moveTo(0, 0);
        ctx.lineTo(0.5, 0); // 0.5m arrow
        ctx.stroke();

        // X axis arrowhead
        ctx.beginPath();
        ctx.fillStyle = '#ff4444';
        ctx.moveTo(0.5, 0);
        ctx.lineTo(0.4, 0.03);
        ctx.lineTo(0.4, -0.03);
        ctx.fill();

        // Y axis (green) - left in robot frame
        ctx.beginPath();
        ctx.strokeStyle = '#44ff44';
        ctx.lineWidth = 0.04;
        ctx.moveTo(0, 0);
        ctx.lineTo(0, 0.5); // 0.5m arrow (positive Y is left in robot frame)
        ctx.stroke();

        // Y axis arrowhead
        ctx.beginPath();
        ctx.fillStyle = '#44ff44';
        ctx.moveTo(0, 0.5);
        ctx.lineTo(0.03, 0.4);
        ctx.lineTo(-0.03, 0.4);
        ctx.fill();
    }

    /**
     * Draw waypoint markers as circles with IDs.
     */
    drawWaypointMarkers() {
        const ctx = this.ctx;

        this.waypoints.forEach((wp, id) => {
            // Draw waypoint circle
            ctx.beginPath();
            ctx.fillStyle = '#ffaa00';
            ctx.arc(wp.x, wp.y, 0.08, 0, 2 * Math.PI); // 8cm radius
            ctx.fill();

            // Draw waypoint outline
            ctx.beginPath();
            ctx.strokeStyle = '#ffcc66';
            ctx.lineWidth = 0.02;
            ctx.arc(wp.x, wp.y, 0.08, 0, 2 * Math.PI);
            ctx.stroke();

            // Draw yaw direction indicator
            ctx.beginPath();
            ctx.strokeStyle = '#ffaa00';
            ctx.lineWidth = 0.02;
            const arrowLen = 0.15;
            ctx.moveTo(wp.x, wp.y);
            ctx.lineTo(
                wp.x + arrowLen * Math.cos(wp.yaw),
                wp.y + arrowLen * Math.sin(wp.yaw)
            );
            ctx.stroke();
        });
    }

    /**
     * Draw the robot position with yaw indicator.
     */
    drawRobot() {
        const ctx = this.ctx;
        const pose = this.robotPose;

        // Draw robot body (circle)
        ctx.beginPath();
        ctx.fillStyle = '#00ff88';
        ctx.arc(pose.x, pose.y, 0.1, 0, 2 * Math.PI); // 10cm radius
        ctx.fill();

        // Draw robot outline
        ctx.beginPath();
        ctx.strokeStyle = '#00ff88';
        ctx.lineWidth = 0.02;
        ctx.arc(pose.x, pose.y, 0.1, 0, 2 * Math.PI);
        ctx.stroke();

        // Draw yaw direction arrow
        ctx.beginPath();
        ctx.strokeStyle = '#00ff88';
        ctx.lineWidth = 0.03;
        const arrowLen = 0.25;
        ctx.moveTo(pose.x, pose.y);
        ctx.lineTo(
            pose.x + arrowLen * Math.cos(pose.yaw),
            pose.y + arrowLen * Math.sin(pose.yaw)
        );
        ctx.stroke();

        // Draw arrowhead
        ctx.beginPath();
        ctx.fillStyle = '#00ff88';
        const headLen = 0.08;
        const angle = pose.yaw;
        const tipX = pose.x + arrowLen * Math.cos(angle);
        const tipY = pose.y + arrowLen * Math.sin(angle);

        ctx.moveTo(tipX, tipY);
        ctx.lineTo(
            tipX - headLen * Math.cos(angle - Math.PI / 6),
            tipY - headLen * Math.sin(angle - Math.PI / 6)
        );
        ctx.lineTo(
            tipX - headLen * Math.cos(angle + Math.PI / 6),
            tipY - headLen * Math.sin(angle + Math.PI / 6)
        );
        ctx.fill();
    }

    /**
     * Draw scale indicator in screen space (not transformed).
     */
    drawScaleIndicator() {
        const ctx = this.ctx;
        const width = this.canvas.width;
        const height = this.canvas.height;

        ctx.save();
        ctx.setTransform(1, 0, 0, 1, 0, 0); // Reset transform

        const startX = width - this.scale - 20;
        const startY = height - 30;

        // Draw scale line
        ctx.strokeStyle = '#fff';
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(startX, startY);
        ctx.lineTo(startX + this.scale, startY);
        ctx.stroke();

        // Draw end caps
        ctx.beginPath();
        ctx.moveTo(startX, startY - 5);
        ctx.lineTo(startX, startY + 5);
        ctx.moveTo(startX + this.scale, startY - 5);
        ctx.lineTo(startX + this.scale, startY + 5);
        ctx.stroke();

        // Draw label
        ctx.fillStyle = '#fff';
        ctx.font = '12px sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText('1m', startX + this.scale / 2, startY - 8);

        ctx.restore();
    }

    /**
     * Fetch robot status from API.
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
            const controller = new AbortController();
            const timeoutId = setTimeout(() => controller.abort(), 2000);

            this.pendingRequest = fetch(`${this.baseUrl}/api/status`, {
                signal: controller.signal,
                headers: { 'Accept': 'application/json' }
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
                console.warn('[WaypointViz] Request timeout');
            } else {
                console.error('[WaypointViz] Fetch failed:', error.message);
            }

            // Back off after too many errors
            if (this.consecutiveErrors >= this.maxConsecutiveErrors) {
                console.warn(`[WaypointViz] Too many errors (${this.consecutiveErrors}), pausing...`);
                await this.sleep(5000);
                this.consecutiveErrors = 0;
            }

            return null;
        } finally {
            this.pendingRequest = null;
        }
    }

    /**
     * Update robot pose from API data.
     *
     * @param {Object} data - Status data from API
     */
    updateRobotPose(data) {
        if (data && data.pose) {
            this.robotPose = {
                x: data.pose.x || 0,
                y: data.pose.y || 0,
                yaw: data.pose.yaw || 0
            };

            // Update UI
            const xEl = document.getElementById('robot-x');
            const yEl = document.getElementById('robot-y');
            const yawEl = document.getElementById('robot-yaw');

            if (xEl) xEl.textContent = this.robotPose.x.toFixed(2);
            if (yEl) yEl.textContent = this.robotPose.y.toFixed(2);
            if (yawEl) yawEl.textContent = `${(this.robotPose.yaw * 180 / Math.PI).toFixed(1)} deg`;

            // Update status indicator
            const indicator = document.getElementById('status-indicator');
            if (indicator) {
                const age = data.pose_age_ms || 0;
                if (age < 0) {
                    indicator.className = 'error';
                } else if (age > 500) {
                    indicator.className = 'stale';
                } else {
                    indicator.className = 'connected';
                }
            }
        }
    }

    /**
     * Main polling loop.
     */
    async start() {
        this.isRunning = true;
        console.log('[WaypointViz] Visualization started');

        const loop = async () => {
            if (!this.isRunning) return;

            // Fetch status and update
            const data = await this.fetchStatus();
            if (data) {
                this.updateRobotPose(data);
            }

            // Redraw
            this.drawWaypoints();

            // Schedule next update
            setTimeout(() => loop(), this.pollIntervalMs);
        };

        loop();
    }

    /**
     * Stop the visualization loop.
     */
    stop() {
        this.isRunning = false;
        console.log('[WaypointViz] Visualization stopped');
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
}

// =============================================================================
// Initialization
// =============================================================================

document.addEventListener('DOMContentLoaded', () => {
    try {
        // Create visualizer with 5 Hz polling
        const visualizer = new WaypointVisualizer('waypoint-canvas', {
            scale: 50, // 50 pixels per meter
            pollIntervalMs: 200 // 5 Hz
        });

        // Start visualization
        visualizer.start();

        // Handle page unload
        window.addEventListener('beforeunload', () => {
            visualizer.stop();
        });

        // Expose to global for debugging
        window.waypointVisualizer = visualizer;

        console.log('[WaypointViz] Initialized successfully');
    } catch (error) {
        console.error('[WaypointViz] Initialization failed:', error);
    }
});

// Export for testing (if using modules)
if (typeof module !== 'undefined' && module.exports) {
    module.exports = { WaypointVisualizer };
}
