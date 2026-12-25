<script lang="ts">
	import type { CharacterBioData } from '#lib/characters/types.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import { Textarea } from '#lib/components/ui/textarea/index.js';

	interface Props {
		bio: CharacterBioData;
		notes: string;
		canEdit: boolean;
		onNotesBlur: () => void;
	}

	let { bio, notes = $bindable(''), canEdit, onNotesBlur }: Props = $props();
</script>

<Card.Root class="min-w-0 rounded-xl border-border/80">
	<Card.Header class="pb-3">
		<Card.Title class="font-serif text-xl font-bold">Bio &amp; Session Notes</Card.Title>
		<Card.Description class="text-xs">
			Appearance, ethos, known languages, background lore, and live session notes.
		</Card.Description>
	</Card.Header>

	<Card.Content>
		<div class="flex flex-col gap-4">
			<div
				class="grid grid-cols-2 gap-3 rounded-xl border border-border/80 bg-muted/20 p-3.5 text-xs sm:grid-cols-4"
			>
				<div class="min-w-0">
					<span class="text-muted-foreground">Ethos</span>
					<p class="font-semibold break-words text-foreground">{bio.ethos || '—'}</p>
				</div>
				<div class="min-w-0">
					<span class="text-muted-foreground">Gender</span>
					<p class="font-semibold break-words text-foreground">{bio.gender || '—'}</p>
				</div>
				<div class="min-w-0">
					<span class="text-muted-foreground">Age</span>
					<p class="font-semibold break-words text-foreground">{bio.age || '—'}</p>
				</div>
				<div class="min-w-0">
					<span class="text-muted-foreground">Deity / Patron</span>
					<p class="font-semibold break-words text-foreground">{bio.deity || '—'}</p>
				</div>
				<div class="min-w-0">
					<span class="text-muted-foreground">Height</span>
					<p class="font-semibold break-words text-foreground">{bio.height || '—'}</p>
				</div>
				<div class="min-w-0">
					<span class="text-muted-foreground">Weight</span>
					<p class="font-semibold break-words text-foreground">{bio.weight || '—'}</p>
				</div>
				<div class="min-w-0">
					<span class="text-muted-foreground">Eyes / Hair</span>
					<p class="font-semibold break-words text-foreground">
						{[bio.eye_colour, bio.hair_colour].filter(Boolean).join(' / ') || '—'}
					</p>
				</div>
				<div class="min-w-0">
					<span class="text-muted-foreground">Skin</span>
					<p class="font-semibold break-words text-foreground">{bio.skin_colour || '—'}</p>
				</div>
			</div>

			{#if bio.languages.length > 0}
				<div class="flex flex-col gap-1 rounded-xl border border-border/80 bg-muted/20 p-3.5">
					<span class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
						Languages
					</span>
					<p class="text-xs font-medium break-words text-foreground">
						{bio.languages.join(', ')}
					</p>
				</div>
			{/if}

			{#if bio.background}
				<div class="flex flex-col gap-1 rounded-xl border border-border/80 bg-muted/20 p-3.5">
					<span class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
						Background
					</span>
					<p class="text-xs leading-relaxed break-words whitespace-pre-line text-foreground">
						{bio.background}
					</p>
				</div>
			{/if}

			<div class="flex flex-col gap-1.5">
				<label
					for="sheet-session-notes"
					class="text-xs font-bold tracking-wider text-muted-foreground uppercase"
				>
					Session Notes
				</label>
				<Textarea
					id="sheet-session-notes"
					rows={5}
					disabled={!canEdit}
					placeholder="Record quest notes, status reminders, or loot..."
					bind:value={notes}
					onblur={onNotesBlur}
				/>
			</div>
		</div>
	</Card.Content>
</Card.Root>
