// SPDX-License-Identifier: GPL-2.0-or-later
/*
 * Awinic AW21024 RGB LED controller (I2C) - rodin (POCO X7 Pro) port.
 *
 * Register map, chip id and the board values below are vendor-verbatim
 * from the 6.6 device-modules tree (drivers/leds/leds-aw21024.{c,h} and
 * rodin-sensor-common.dtsi: aw21024_led@30 on i2c11, reset GPIO3,
 * clk_pwm=1, led_current=63, led_wb{r,g,b}=255, brightness=125).
 *
 * Deliberately NOT ported from the vendor driver: the sysfs "reg"
 * attribute (arbitrary register write from userspace), the "effect"
 * pattern tables and the breath sequences.  Brightness is the only
 * runtime knob, exactly like the vendor brightness workqueue, which
 * writes the global-current register (GCCR) directly.
 *
 * The rodin DT node stays status="disabled" until pinctrl/clocks for
 * i2c11 and the reset GPIO are ported and measured; this driver only
 * proves it compiles and binds by chip id.  NAO-FLASHABLE, HW=0.
 */
#include <linux/bitfield.h>
#include <linux/delay.h>
#include <linux/gpio/consumer.h>
#include <linux/i2c.h>
#include <linux/leds.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/regmap.h>

#define AW21024_REG_GCR		0x00
#define AW21024_REG_BR0		0x01
#define AW21024_REG_UPDATE	0x49
#define AW21024_REG_GCCR	0x6e
#define AW21024_REG_VER		0x7e
#define AW21024_REG_RESET	0x7f
#define AW21024_REG_WBR		0x90
#define AW21024_REG_WBG		0x91
#define AW21024_REG_WBB		0x92
#define AW21024_REG_PATCFG	0xa0
#define AW21024_REG_PATGO	0xa1
#define AW21024_REG_FADEL	0xa7
#define AW21024_REG_GCOLR	0xa8
#define AW21024_REG_GCOLG	0xa9
#define AW21024_REG_GCOLB	0xaa
#define AW21024_REG_GCFG0	0xab
#define AW21024_REG_GCFG1	0xac

#define AW21024_CHIP_ID		0x18
#define AW21024_GCR_CHIP_EN	BIT(0)
#define AW21024_GCR_CLK_MASK	GENMASK(6, 4)
#define AW21024_GCR_APSE	BIT(7)

struct aw21024 {
	struct regmap *regmap;
	struct led_classdev cdev;
	struct gpio_desc *reset;
	u32 clk_pwm;
	u32 led_current;
	u32 wb[3];
	bool apse;
};

static int aw21024_brightness_set(struct led_classdev *cdev,
				  enum led_brightness brightness)
{
	struct aw21024 *aw = container_of(cdev, struct aw21024, cdev);

	/* Vendor semantics: brightness is written straight to GCCR. */
	return regmap_write(aw->regmap, AW21024_REG_GCCR, brightness);
}

static int aw21024_hw_reset(struct aw21024 *aw)
{
	if (!aw->reset)
		return 0;

	/* Vendor sequence: drive low, then high to leave reset. */
	gpiod_set_value_cansleep(aw->reset, 0);
	usleep_range(2000, 4000);
	gpiod_set_value_cansleep(aw->reset, 1);
	usleep_range(2000, 4000);
	return 0;
}

static int aw21024_init(struct aw21024 *aw)
{
	/*
	 * Vendor "all leds on" sequence (leds-aw21024-reg.h), except
	 * GCCR starts at 0: the LED stays off until userspace asks.
	 */
	static const struct reg_sequence seq[] = {
		{ AW21024_REG_BR0, 0x60 },
		{ AW21024_REG_GCFG0, 0xff },
		{ AW21024_REG_GCFG1, 0x00 },
		{ AW21024_REG_PATCFG, 0x00 },
		{ AW21024_REG_PATGO, 0x00 },
		{ AW21024_REG_GCOLR, 0xff },
		{ AW21024_REG_GCOLG, 0xff },
		{ AW21024_REG_GCOLB, 0xff },
		{ AW21024_REG_FADEL, 0x66 },
		{ AW21024_REG_UPDATE, 0x00 },
	};
	unsigned int gcr;
	int ret;

	gcr = AW21024_GCR_CHIP_EN | FIELD_PREP(AW21024_GCR_CLK_MASK, aw->clk_pwm);
	if (aw->apse)
		gcr |= AW21024_GCR_APSE;

	ret = regmap_write(aw->regmap, AW21024_REG_GCR, gcr);
	if (ret)
		return ret;
	usleep_range(200, 300);

	ret = regmap_write(aw->regmap, AW21024_REG_GCCR, 0);
	if (ret)
		return ret;
	ret = regmap_write(aw->regmap, AW21024_REG_WBR, aw->wb[0]);
	if (ret)
		return ret;
	ret = regmap_write(aw->regmap, AW21024_REG_WBG, aw->wb[1]);
	if (ret)
		return ret;
	ret = regmap_write(aw->regmap, AW21024_REG_WBB, aw->wb[2]);
	if (ret)
		return ret;

	return regmap_multi_reg_write(aw->regmap, seq, ARRAY_SIZE(seq));
}

static int aw21024_parse_dt(struct device *dev, struct aw21024 *aw)
{
	struct device_node *np = dev->of_node;

	/* Vendor defaults when a property is absent; ranges fail-closed. */
	aw->clk_pwm = 1;
	aw->led_current = 63;
	aw->wb[0] = 255;
	aw->wb[1] = 255;
	aw->wb[2] = 255;
	if (!np)
		return 0;

	/* Ausente = default do vendor; presente e malformado = FAIL. */
	{
		struct {
			const char *name;
			u32 *val;
		} props[] = {
			{ "clk_pwm", &aw->clk_pwm },
			{ "led_current", &aw->led_current },
			{ "led_wbr", &aw->wb[0] },
			{ "led_wbg", &aw->wb[1] },
			{ "led_wbb", &aw->wb[2] },
		};
		unsigned int i;

		for (i = 0; i < ARRAY_SIZE(props); i++) {
			if (!of_property_present(np, props[i].name))
				continue;
			if (of_property_read_u32(np, props[i].name,
						 props[i].val))
				return dev_err_probe(dev, -EINVAL,
						     "aw21024 DT %s malformado\n",
						     props[i].name);
		}
	}
	aw->apse = of_property_read_bool(np, "apse_mode");

	if (aw->clk_pwm > 7 || aw->led_current > 255 ||
	    aw->wb[0] > 255 || aw->wb[1] > 255 || aw->wb[2] > 255)
		return dev_err_probe(dev, -EINVAL,
				     "aw21024 DT value out of range\n");
	return 0;
}

static const struct regmap_config aw21024_regmap_config = {
	.reg_bits = 8,
	.val_bits = 8,
	.max_register = AW21024_REG_GCFG1,
};

static int aw21024_probe(struct i2c_client *client)
{
	struct device *dev = &client->dev;
	struct aw21024 *aw;
	unsigned int id, ver;
	int ret;

	aw = devm_kzalloc(dev, sizeof(*aw), GFP_KERNEL);
	if (!aw)
		return -ENOMEM;

	aw->regmap = devm_regmap_init_i2c(client, &aw21024_regmap_config);
	if (IS_ERR(aw->regmap))
		return dev_err_probe(dev, PTR_ERR(aw->regmap), "regmap\n");

	ret = aw21024_parse_dt(dev, aw);
	if (ret)
		return ret;

	aw->reset = devm_gpiod_get_optional(dev, "reset", GPIOD_OUT_LOW);
	if (IS_ERR(aw->reset))
		return dev_err_probe(dev, PTR_ERR(aw->reset), "reset gpio\n");

	aw21024_hw_reset(aw);

	/* Fail-closed: never bind a different chip that answers at 0x30. */
	ret = regmap_read(aw->regmap, AW21024_REG_RESET, &id);
	if (ret)
		return dev_err_probe(dev, ret, "read chip id\n");
	if (id != AW21024_CHIP_ID)
		return dev_err_probe(dev, -ENODEV,
				     "chip id 0x%02x != AW21024 0x%02x\n",
				     id, AW21024_CHIP_ID);
	ret = regmap_read(aw->regmap, AW21024_REG_VER, &ver);
	if (ret)
		return dev_err_probe(dev, ret, "read chip version\n");
	dev_info(dev, "AW21024 id 0x%02x ver 0x%02x\n", id, ver);

	ret = aw21024_init(aw);
	if (ret)
		return dev_err_probe(dev, ret, "init\n");

	aw->cdev.name = "aw21024_led";
	aw->cdev.max_brightness = 255;
	aw->cdev.brightness_set_blocking = aw21024_brightness_set;
	i2c_set_clientdata(client, aw);

	return devm_led_classdev_register(dev, &aw->cdev);
}

static void aw21024_remove(struct i2c_client *client)
{
	struct aw21024 *aw = i2c_get_clientdata(client);

	regmap_write(aw->regmap, AW21024_REG_GCCR, 0);
	regmap_update_bits(aw->regmap, AW21024_REG_GCR,
			   AW21024_GCR_CHIP_EN, 0);
}

static const struct of_device_id aw21024_of_match[] = {
	{ .compatible = "awinic,aw21024_led" },
	{ }
};
MODULE_DEVICE_TABLE(of, aw21024_of_match);

static const struct i2c_device_id aw21024_id[] = {
	{ "aw21024_led" },
	{ }
};
MODULE_DEVICE_TABLE(i2c, aw21024_id);

static struct i2c_driver aw21024_driver = {
	.driver = {
		.name = "leds-aw21024",
		.of_match_table = aw21024_of_match,
	},
	.probe = aw21024_probe,
	.remove = aw21024_remove,
	.id_table = aw21024_id,
};
module_i2c_driver(aw21024_driver);

MODULE_DESCRIPTION("Awinic AW21024 RGB LED driver");
MODULE_LICENSE("GPL");
