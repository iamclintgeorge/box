// Live CPU temperature, memory and storage, mirroring the Flutter app's dashboard
// (specs/phase-6-sign-in-and-dashboard.md) for whoever is on Desk instead.
// Scoped so its helpers don't collide with box_settings.js; Desk evaluates page scripts globally.
(() => {
	frappe.pages["box-dashboard"].on_page_load = function (wrapper) {
		new BoxDashboard(wrapper);
	};

	const REFRESH_MS = 5000;

	class BoxDashboard {
		constructor(wrapper) {
			this.wrapper = wrapper;
			this.page = frappe.ui.make_app_page({
				parent: wrapper,
				title: __("Box Dashboard"),
				single_column: true,
			});
			this.page.set_secondary_action(__("Refresh"), () => this.load(), "refresh-cw");
			this.$root = $(
				`<div class="fb-page"><div class="fb-dots"></div><div class="fb-content"></div></div>`
			);
			this.$content = this.$root.find(".fb-content");
			this.$root.appendTo(this.page.body);
			this.$content.html(this.skeleton());
			this.load();
			setInterval(() => this.is_visible() && this.load(), REFRESH_MS);
		}

		async load() {
			try {
				const [info, stats] = await Promise.all([
					call("frappe_box_app.api.box_info"),
					call("frappe_box_app.api.system_stats"),
				]);
				this.$content.html(this.hero(info) + this.system(stats));
			} catch (error) {
				this.show_error();
			}
		}

		is_visible() {
			return $(this.wrapper).is(":visible");
		}

		hero(info) {
			const badge = info.provisioning_complete
				? badge_html(__("Provisioned"), "green")
				: badge_html(__("Not provisioned"));
			return `
				<div class="fb-card fb-hero">
					<div class="fb-icon-tile">${frappe.utils.icon("box", "md")}</div>
					<div>
						<div class="fb-hero__title">${esc(info.box_name || __("Frappe Box"))}${badge}</div>
						<div class="fb-meta">frappe.local · ${esc(info.ip_address)}</div>
					</div>
				</div>`;
		}

		system(stats) {
			return `
				<section>
					<div class="fb-section-head"><h2>${__("System")}</h2><span>${__(
				"Updates every 5 seconds"
			)}</span></div>
					<div class="fb-tiles">
						${tile("thermometer", __("CPU temperature"), temperature(stats.cpu_temperature_celsius), null)}
						${tile("memory-stick", __("Memory"), usage(stats.memory), fraction(stats.memory))}
						${tile("hard-drive", __("Storage"), usage(stats.storage), fraction(stats.storage))}
					</div>
				</section>`;
		}

		skeleton() {
			const bone = (width, height) =>
				`<span class="fb-skeleton" style="width:${width};height:${height}px"></span>`;
			const skeleton_tile = `
				<div class="fb-card fb-tile">
					${bone("40px", 40)}
					<div class="fb-tile__body">${bone("50%", 10)}<div style="height:8px"></div>${bone("70%", 16)}</div>
				</div>`;
			return `
				<div class="fb-card fb-hero">${bone("40px", 40)}<div style="flex:1">${bone(
				"30%",
				14
			)}<div style="height:8px"></div>${bone("20%", 10)}</div></div>
				<section>
					<div class="fb-section-head"><h2>${__("System")}</h2></div>
					<div class="fb-tiles">${skeleton_tile.repeat(3)}</div>
				</section>`;
		}

		show_error() {
			this.$content.html(`
				<div class="fb-card fb-empty">
					<div class="fb-icon-tile">${frappe.utils.icon("circle-alert", "md")}</div>
					<div>${__("Couldn't reach your Frappe Box.")}</div>
					<button class="fb-btn fb-retry">${__("Retry")}</button>
				</div>`);
			this.$content.find(".fb-retry").on("click", () => this.load());
		}
	}

	function tile(icon, label, reading, fill) {
		const bar =
			fill == null
				? `<div class="fb-bar fb-bar--hidden"></div>`
				: `<div class="fb-bar"><i style="width:${fill}%"></i></div>`;
		return `
			<div class="fb-card fb-tile">
				<div class="fb-icon-tile">${frappe.utils.icon(icon, "md")}</div>
				<div class="fb-tile__body">
					<div class="fb-meta" style="margin-top:0">${label}</div>
					<div class="fb-tile__value">${reading}</div>
					${bar}
				</div>
			</div>`;
	}

	function temperature(celsius) {
		return celsius == null ? "—" : `${celsius.toFixed(1)}<small> °C</small>`;
	}

	function usage({ used_bytes, total_bytes }) {
		return `${gigabytes(used_bytes)}<small> ${__("of {0} GB", [
			gigabytes(total_bytes),
		])}</small>`;
	}

	function fraction({ used_bytes, total_bytes }) {
		return total_bytes ? Math.min(100, (100 * used_bytes) / total_bytes) : 0;
	}

	function gigabytes(bytes) {
		return (bytes / 1024 ** 3).toFixed(1);
	}

	function badge_html(label, theme) {
		return `<span class="fb-badge${theme ? ` fb-badge--${theme}` : ""}">${label}</span>`;
	}

	function esc(value) {
		return frappe.utils.escape_html(value ?? "");
	}

	function call(method, args) {
		return frappe.call({ method, args, freeze: false }).then((r) => r.message);
	}
})();
