<script lang="ts">
	import { page } from '$app/state';
	import CompendiumItemPage from '#lib/compendium/item/CompendiumItemPage.svelte';
</script>

<CompendiumItemPage rawType={page.params.type ?? ''} rawIdentifier={page.params.item ?? ''} />
