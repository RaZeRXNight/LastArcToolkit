<script lang="ts">
	import NavMenu from '#lib/components/NavMenu.svelte';
	import type { LayoutProps } from './$types';

	let { children }: LayoutProps = $props();
</script>

<div class="flex min-h-dvh w-full scroll-pt-20 flex-col bg-background text-foreground">
	<NavMenu fullWidth />
	<div class="flex w-full min-w-0 flex-1 flex-col">
		{@render children()}
	</div>
</div>
