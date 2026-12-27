/* Mutante (a): registra porta sem provider CC/PD. */
int probe(void *dev, void *cap)
{
	return typec_register_port(dev, cap);
}
