"""Modelo canonico w12-73-usb12: gadget composto ECM+ACM, somente desenho.

NAO-FLASHABLE, HW=0, authorizes=false. O ECM 0 drops do 6.6 e somente
referencia historica; nao prova enumeracao, throughput nem drops no 7.3.
"""
USB12_GATES = ["vid-pid-atribuido", "binding-udc-mtu3", "configfs-aplicado",
               "enumeracao-host-prova", "privacidade-identidade", "ok-explicito-hw"]
USB12_ELEMENTOS = ["device-composto", "iad-ecm", "iad-acm", "ecm-control",
                   "ecm-data", "acm-control", "acm-data", "endpoints",
                   "configfs-desenho", "enumeracao"]
USB12_ORDEM = ["criar-gadget-desenho", "criar-funcao-ecm", "criar-funcao-acm",
               "linkar-ecm-c1", "linkar-acm-c1", "vincular-udc-desenho"]
USB12_ENDPOINTS = [("ecm-notify", "ecm", "interrupt", "in", 64),
                   ("ecm-bulk-out", "ecm", "bulk", "out", 512),
                   ("ecm-bulk-in", "ecm", "bulk", "in", 512),
                   ("acm-notify", "acm", "interrupt", "in", 64),
                   ("acm-bulk-out", "acm", "bulk", "out", 512),
                   ("acm-bulk-in", "acm", "bulk", "in", 512)]
