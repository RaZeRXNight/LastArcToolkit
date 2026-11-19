<script lang="ts">
	import { NavigationMenu as NavigationMenuPrimitive } from 'bits-ui';
	import { cn } from '#lib/utils.js';

	let {
		ref = $bindable(null),
		value = $bindable(''),
		class: className,
		children,
		...restProps
	}: NavigationMenuPrimitive.SubProps = $props();
</script>

<NavigationMenuPrimitive.Sub
	bind:ref
	bind:value
	data-slot="navigation-menu-sub"
	class={cn('relative', className)}
	{...restProps}
>
	{@render children?.()}
</NavigationMenuPrimitive.Sub>
