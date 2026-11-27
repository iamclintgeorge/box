// Box identity, saved WiFi networks (Flutter's Phase 7) and remote access, from Desk instead of the phone.
// Scoped so its helpers don't collide with box_dashboard.js; Desk evaluates page scripts globally.
(() => {
	frappe.pages["box-settings"].on_page_load = function (wrapper) {
		new BoxSettings(wrapper);
	};

	class BoxSettings {
		constructor(wrapper) {
			this.page = frappe.ui.make_app_page({
				parent: wrapper,
				title: __("Box Settings"),
				single_column: true,
			});
			const $content = $(`<div class="fb-page"><div class="fb-content"></div></div>`)
				.appendTo(this.page.body)
				.find(".fb-content");
			this.$box = $("<section></section>").appendTo($content);
			this.$wifi = $("<section></section>").appendTo($content);
			this.$remote = $("<section></section>").appendTo($content);
			this.load_box();
			this.load_wifi();
			this.load_remote();
		}

		async load_box() {
			this.$box.html(section(__("Box"), skeleton_rows(4)));
			const info = await call("frappe_box_app.api.box_info");
			this.$box.html(section(__("Box"), box_rows(info)));
			bind_copy(this.$box);
		}

		async load_wifi() {
			const add = `<button class="fb-btn fb-add-network">${frappe.utils.icon(
				"plus",
				"sm"
			)}${__("Add network")}</button>`;
			this.$wifi.html(section(__("WiFi networks"), skeleton_rows(2), add));
			try {
				const { networks, connected } = await call(
					"frappe_box_app.api.list_wifi_networks",
					{},
					{ silent: true }
				);
				this.$wifi.html(section(__("WiFi networks"), wifi_rows(networks, connected), add));
			} catch (error) {
				this.$wifi.html(
					section(
						__("WiFi networks"),
						retry_html(__("Couldn't reach the box's WiFi service.")),
						add
					)
				);
				this.$wifi.find(".fb-retry").on("click", () => this.load_wifi());
			}
			this.$wifi.find(".fb-add-network").on("click", () => this.add_network());
			this.$wifi
				.find(".fb-forget")
				.on("click", (event) => this.forget($(event.currentTarget).attr("data-ssid")));
		}

		async load_remote() {
			this.$remote.html(section(__("Remote access"), skeleton_rows(1)));
			try {
				this.show_remote(
					await call("frappe_box_app.api.remote_access_status", {}, { silent: true })
				);
			} catch (error) {
				this.$remote.html(
					section(
						__("Remote access"),
						retry_html(__("Couldn't reach the box's remote access service."))
					)
				);
				this.$remote.find(".fb-retry").on("click", () => this.load_remote());
			}
		}

		show_remote(status) {
			this.$remote.html(section(__("Remote access"), remote_rows(status)));
			bind_copy(this.$remote);
			this.$remote
				.find(".fb-switch")
				.on("click", () =>
					this.update_remote("set_remote_access_enabled", { enabled: !status.enabled })
				);
			this.$remote.find(".fb-save-domain").on("click", () => {
				const domain = this.$remote.find(".fb-input").val().trim();
				this.update_remote("set_remote_access_custom_domain", { domain: domain || null });
			});
		}

		async update_remote(method, args) {
			await call(`frappe_box_app.api.${method}`, args);
			this.load_remote();
		}

		forget(ssid) {
			frappe.confirm(
				__("Forget {0}? The box won't rejoin it automatically.", [esc(ssid)]),
				async () => {
					await call("frappe_box_app.api.remove_wifi_network", { ssid });
					this.load_wifi();
				}
			);
		}

		add_network() {
			const dialog = new frappe.ui.Dialog({
				title: __("Add network"),
				fields: [
					{ fieldname: "ssid", label: __("Network name"), fieldtype: "Data", reqd: 1 },
					{
						fieldname: "password",
						label: __("Password"),
						fieldtype: "Password",
						reqd: 1,
					},
				],
				primary_action_label: __("Add"),
				primary_action: async (values) => {
					await call("frappe_box_app.api.add_wifi_network", values);
					dialog.hide();
					this.load_wifi();
				},
			});
			dialog.show();
		}
	}

	function box_rows(info) {
		const badge = info.provisioning_complete
			? badge_html(__("Provisioned"), "green")
			: badge_html(__("Not provisioned"));
		const ssh = `ssh <user>@${info.ip_address}`;
		return [
			row(
				__("Name"),
				`<span class="fb-row__value">${esc(info.box_name || "—")}</span>${badge}`
			),
			row(__("Serial number"), value(info.serial_number || "—")),
			row(__("IP address"), value(info.ip_address)),
			row(
				__("SSH"),
				`<code class="fb-code">${esc(ssh)}</code>${copy_button(ssh)}`,
				__("Sign in to the box from a terminal on the same network.")
			),
		].join("");
	}

	function wifi_rows(networks, connected) {
		if (!networks.length) return `<div class="fb-empty">${__("No saved networks yet.")}</div>`;
		return networks.map((ssid) => wifi_row(ssid, ssid === connected)).join("");
	}

	function wifi_row(ssid, is_connected) {
		return `
			<div class="fb-row">
				<div class="fb-icon-tile fb-icon-tile--small">${frappe.utils.icon("wifi", "sm")}</div>
				<div class="fb-row__label"><div class="fb-row__title">${esc(ssid)}</div></div>
				${is_connected ? badge_html(__("Connected"), "green") : ""}
				<div class="dropdown">
					<button class="fb-btn fb-btn--ghost fb-btn--icon" data-toggle="dropdown" aria-label="${__(
						"More options"
					)}">
						${frappe.utils.icon("ellipsis", "sm")}
					</button>
					<div class="dropdown-menu dropdown-menu-right">
						<a class="dropdown-item text-danger fb-forget" data-ssid="${esc(ssid)}">${__("Forget network")}</a>
					</div>
				</div>
			</div>`;
	}

	function remote_rows(status) {
		const toggle = `<button class="fb-switch" role="switch" aria-checked="${
			status.enabled ? "true" : "false"
		}" aria-label="${__("Remote access")}"></button>`;
		const rows = [row(__("Reach your box from anywhere"), toggle, remote_description(status))];
		if (status.enabled) {
			rows.push(row(__("Address"), value(status.subdomain) + copy_button(status.subdomain)));
			rows.push(custom_domain_row(status));
		}
		return rows.join("");
	}

	function remote_description(status) {
		return status.enabled
			? __("Traffic goes through an encrypted relay. Your box still asks you to sign in.")
			: __("Off. Your box is only reachable on its own network.");
	}

	function custom_domain_row(status) {
		const domain_badge = {
			pending: badge_html(__("Verifying"), "amber"),
			live: badge_html(__("Live"), "green"),
			failed: badge_html(__("Couldn't verify")),
		}[status.custom_domain_status];
		const title = `${__("Custom domain")}${domain_badge || ""}`;
		const control = `
			<input class="fb-input" aria-label="${__(
				"Custom domain"
			)}" placeholder="box.example.com" value="${esc(status.custom_domain || "")}">
			<button class="fb-btn fb-save-domain">${__("Save")}</button>`;
		return row(
			title,
			control,
			__("Add a CNAME record pointing to {0}.", [esc(status.subdomain)])
		);
	}

	function section(title, body, action = "") {
		return `
			<div class="fb-section-head"><h2>${title}</h2>${action}</div>
			<div class="fb-card">${body}</div>`;
	}

	function row(title, control, description) {
		return `
			<div class="fb-row">
				<div class="fb-row__label">
					<div class="fb-row__title">${title}</div>
					${description ? `<div class="fb-meta">${description}</div>` : ""}
				</div>
				${control}
			</div>`;
	}

	function skeleton_rows(count) {
		const bone = (width) =>
			`<span class="fb-skeleton" style="width:${width};height:12px"></span>`;
		return `<div class="fb-row"><div class="fb-row__label">${bone("30%")}</div>${bone(
			"18%"
		)}</div>`.repeat(count);
	}

	function retry_html(message) {
		return `<div class="fb-empty"><div>${message}</div><button class="fb-btn fb-retry">${__(
			"Retry"
		)}</button></div>`;
	}

	function copy_button(text) {
		return `<button class="fb-btn fb-btn--ghost fb-btn--icon fb-copy" data-copy="${esc(
			text
		)}" aria-label="${__("Copy")}">${frappe.utils.icon("copy", "sm")}</button>`;
	}

	function bind_copy($section) {
		$section
			.find(".fb-copy")
			.on("click", (event) =>
				frappe.utils.copy_to_clipboard($(event.currentTarget).attr("data-copy"))
			);
	}

	function value(text) {
		return `<span class="fb-row__value">${esc(text)}</span>`;
	}

	function badge_html(label, theme) {
		return `<span class="fb-badge${theme ? ` fb-badge--${theme}` : ""}">${label}</span>`;
	}

	function esc(text) {
		return frappe.utils.escape_html(text ?? "");
	}

	// `silent` loads report failure inline (retry) rather than as a dialog.
	function call(method, args, { silent = false } = {}) {
		return frappe.call({ method, args, silent }).then((r) => r.message);
	}
})();
