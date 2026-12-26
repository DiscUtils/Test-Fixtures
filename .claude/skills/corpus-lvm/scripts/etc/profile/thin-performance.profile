# As lvm2's conf/thin-performance.profile: LVM_SYSTEM_DIR is this folder's parent, and a volume may name the profile (LVM-LV-005)
allocation {
	thin_pool_chunk_size_policy = "performance"
	thin_pool_zero = 0
}
