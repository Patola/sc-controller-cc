# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""A Qt6 interface for SC Controller, as a separate program (issue #28).

It talks to the daemon over its socket and handles profile files with
`sccprofile`. It never imports `scc_cc`, and is written without reference to it;
see `README.md`.
"""
